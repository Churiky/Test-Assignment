import glob
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from dotenv import load_dotenv
from google import genai

TEST_3_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(TEST_3_DIR)
TEST_1_DIR = os.path.join(ROOT_DIR, "Test_1")
TEST_2_DIR = os.path.join(ROOT_DIR, "Test_2")
STATE_FILE = os.path.join(TEST_3_DIR, "article_state.json")

sys.path.insert(0, TEST_1_DIR)
sys.path.insert(0, TEST_2_DIR)

import scraper
import Upload


def load_environment():
    env_path = os.path.join(ROOT_DIR, ".env")
    if os.path.exists(env_path):
        load_dotenv(env_path, override=True)
    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        raise RuntimeError("Missing required GEMINI_API_KEY environment variable.")


def state_matches_store(data, store_id):
    if not store_id:
        return True
    recorded_store = (data.get("store_id") or "").strip()
    if recorded_store:
        return recorded_store == store_id
    articles = data.get("articles", {})
    if not articles:
        return True
    prefix = f"{store_id}/documents/"
    return all(
        (entry.get("vector_store_document_id") or "").startswith(prefix)
        for entry in articles.values()
        if isinstance(entry, dict)
    )


def load_state(state_path=STATE_FILE, store_id=None):
    if not os.path.exists(state_path):
        return {"store_id": store_id or "", "articles": {}}
    try:
        with open(state_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict) and isinstance(data.get("articles"), dict):
            if store_id and not state_matches_store(data, store_id):
                return {"store_id": store_id, "articles": {}}
            if store_id and not data.get("store_id"):
                data["store_id"] = store_id
            return data
    except (OSError, ValueError):
        pass
    return {"store_id": store_id or "", "articles": {}}


def save_state(state, state_path=STATE_FILE):
    temp_path = f"{state_path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2, ensure_ascii=False)
    os.replace(temp_path, state_path)


def canonicalize_article_url(url):
    parsed = urlparse(url.strip())
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path.rstrip('/')}"


def extract_article_metadata(filepath):
    with open(filepath, "r", encoding="utf-8") as handle:
        content = handle.read()
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    url_match = re.search(r"^Article URL:\s*(.+)$", content, re.MULTILINE)
    article_url = url_match.group(1).strip() if url_match else ""
    canonical_url = canonicalize_article_url(article_url) if article_url else ""
    article_id = ""
    if article_url:
        path = urlparse(article_url).path
        id_match = re.search(r"/articles/(\d+)", path)
        if id_match:
            article_id = id_match.group(1)
    identifier = canonical_url or article_id or os.path.basename(filepath)
    return {
        "identifier": identifier,
        "article_id": article_id,
        "content_hash": content_hash,
        "article_url": article_url,
        "filepath": filepath,
    }


def delete_old_document(client, document_id):
    if not document_id:
        return
    try:
        client.file_search_stores.documents.delete(
            name=document_id,
            config={"force": True},
        )
    except Exception as exc:
        message = str(exc)
        if "404" in message or "NOT_FOUND" in message:
            return
        raise


def sync_articles(
    articles_dir=None,
    state_path=STATE_FILE,
    client=None,
    upload_fn=None,
    delete_fn=None,
    store_id=None,
    sleep_seconds=1.0,
):
    if articles_dir is None:
        articles_dir = scraper.ARTICLES_DIR
    if client is None:
        client = genai.Client()
    if store_id is None:
        store_id = Upload.resolve_store_id(client)
    if upload_fn is None:
        upload_fn = Upload.upload_single_file
    if delete_fn is None:
        delete_fn = delete_old_document

    state = load_state(state_path, store_id=store_id)
    articles_state = state["articles"]

    md_files = sorted(glob.glob(os.path.join(articles_dir, "*.md")))
    discovered_count = len(md_files)
    added_count = 0
    updated_count = 0
    skipped_count = 0
    upload_success = 0
    upload_failed = 0

    for filepath in md_files:
        meta = extract_article_metadata(filepath)
        identifier = meta["identifier"]
        article_id = meta["article_id"]
        content_hash = meta["content_hash"]
        article_url = meta["article_url"]

        existing = articles_state.get(identifier)
        if existing is None:
            status = "ADDED"
        elif existing.get("content_hash") != content_hash:
            status = "UPDATED"
        else:
            status = "SKIPPED"

        if status == "SKIPPED":
            skipped_count += 1
            continue

        if status == "ADDED":
            added_count += 1
        else:
            updated_count += 1

        try:
            new_doc_id = upload_fn(client, filepath, store_id)
            if status == "UPDATED":
                old_doc_id = existing.get("vector_store_document_id")
                if old_doc_id and old_doc_id != new_doc_id:
                    delete_fn(client, old_doc_id)

            articles_state[identifier] = {
                "article_id": article_id,
                "content_hash": content_hash,
                "vector_store_document_id": new_doc_id,
                "article_url": article_url,
            }
            save_state(state, state_path)
            upload_success += 1
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
        except Exception as exc:
            upload_failed += 1
            print(f"Error syncing {os.path.basename(filepath)}: {exc}", file=sys.stderr)

    return {
        "discovered": discovered_count,
        "added": added_count,
        "updated": updated_count,
        "skipped": skipped_count,
        "upload_success": upload_success,
        "upload_failed": upload_failed,
    }


def main():
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        load_environment()
        scraper.run_scraper()
        summary = sync_articles()
    except Exception as exc:
        print(f"Timestamp: {timestamp}")
        print(f"Pipeline error: {exc}", file=sys.stderr)
        print("Status: FAILED")
        return 1

    status = "SUCCESS" if summary["upload_failed"] == 0 and summary["discovered"] > 0 else "FAILED"
    print("Daily Article Synchronization")
    print(f"Timestamp: {timestamp}")
    print(f"Discovered: {summary['discovered']}")
    print(f"Added: {summary['added']}")
    print(f"Updated: {summary['updated']}")
    print(f"Skipped: {summary['skipped']}")
    print(f"Upload successful: {summary['upload_success']}")
    print(f"Upload failed: {summary['upload_failed']}")
    print(f"Status: {status}")
    return 0 if status == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
