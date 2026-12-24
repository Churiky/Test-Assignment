import glob
import json
import os
import time
from dotenv import load_dotenv
from google import genai

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(os.path.dirname(BASE_DIR), ".env"), override=True)
STORE_CONFIG_FILE = os.path.join(BASE_DIR, "store_config.json")


def load_saved_store_id(config_path=STORE_CONFIG_FILE):
    if not os.path.exists(config_path):
        return ""
    try:
        with open(config_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            return (data.get("store_id") or "").strip()
    except (OSError, ValueError):
        pass
    return ""


def save_store_id(store_id, config_path=STORE_CONFIG_FILE):
    temp_path = f"{config_path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump({"store_id": store_id}, handle, indent=2)
    os.replace(temp_path, config_path)


def resolve_store_id(client, config_path=STORE_CONFIG_FILE, display_name="optibot-knowledge-base"):
    env_store_id = (os.environ.get("GEMINI_FILE_SEARCH_STORE_ID") or "").strip()
    if env_store_id:
        store = client.file_search_stores.get(name=env_store_id)
        return store.name

    saved_store_id = load_saved_store_id(config_path)
    if saved_store_id:
        try:
            store = client.file_search_stores.get(name=saved_store_id)
            return store.name
        except Exception:
            pass

    created_store = client.file_search_stores.create(config={"display_name": display_name})
    save_store_id(created_store.name, config_path)
    return created_store.name


def upload_single_file(client, filepath, store_id, poll_interval=2, max_wait_seconds=120):
    filename = os.path.basename(filepath)
    operation = client.file_search_stores.upload_to_file_search_store(
        file=filepath,
        file_search_store_name=store_id,
        config={
            "display_name": filename,
            "chunking_config": {
                "white_space_config": {
                    "max_tokens_per_chunk": 500,
                    "max_overlap_tokens": 50
                }
            }
        }
    )
    elapsed = 0
    while not operation.done:
        if elapsed >= max_wait_seconds:
            raise TimeoutError(f"Timed out waiting for indexing of {filename}")
        time.sleep(poll_interval)
        elapsed += poll_interval
        operation = client.operations.get(operation)
    if operation.error:
        raise RuntimeError(f"Upload failed for {filename}: {operation.error}")
    if operation.response and operation.response.document_name:
        return operation.response.document_name
    return operation.name


if __name__ == "__main__":
    client = genai.Client()
    active_store_id = resolve_store_id(client)
    print(f"Using File Search Store: {active_store_id}")

    ARTICLES_PATTERN = os.path.join(os.path.dirname(BASE_DIR), "Test_1", "Articles", "*.md")

    md_files = sorted(glob.glob(ARTICLES_PATTERN))
    print(f"Tìm thấy {len(md_files)} file trong '{ARTICLES_PATTERN}'. Bắt đầu upload...")

    for idx, filepath in enumerate(md_files, 1):
        filename = os.path.basename(filepath)
        upload_single_file(client, filepath, active_store_id)
        print(f"[{idx}/{len(md_files)}] Đã upload & embed: {filename}")
        time.sleep(2)

    print("Hoàn tất nạp Vector Store!")
