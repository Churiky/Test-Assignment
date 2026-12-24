import os
import re
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify

TARGET_ARTICLE_COUNT = 399

API_URL = "https://support.optisigns.com/api/v2/help_center/articles.json"
REQUEST_TIMEOUT = 20
MAX_RETRIES = 3
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARTICLES_DIR = os.path.join(BASE_DIR, "articles")

UNWANTED_TAGS = [
    "nav",
    "header",
    "footer",
    "aside",
    "script",
    "style",
    "noscript",
    "form",
    "button",
]

UNWANTED_PATTERNS = re.compile(
    r"(nav|breadcrumb|footer|header|cookie|banner|chat|widget|search|advert|promo|sidebar)",
    re.IGNORECASE,
)


def validate_target_count(count):
    if isinstance(count, bool) or not isinstance(count, int) or count <= 30:
        raise ValueError("TARGET_ARTICLE_COUNT must be an integer greater than 30.")


def fetch_json_with_retries(session, url, params=None):
    for attempt in range(MAX_RETRIES):
        try:
            response = session.get(url, params=params, timeout=REQUEST_TIMEOUT)
            if response.status_code == 429 or response.status_code >= 500:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError):
            if attempt == MAX_RETRIES - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Failed to fetch API response.")


def build_slug(html_url, title, article_id):
    path = urlparse(html_url).path.rstrip("/")
    last_segment = path.split("/")[-1] if path else ""
    cleaned = re.sub(r"^\d+-", "", last_segment)
    slug = re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")
    if not slug:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or f"article-{article_id}"


def canonicalize_url(url):
    parsed = urlparse(url.strip())
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path.rstrip('/')}"


def clean_html(html_body):
    soup = BeautifulSoup(html_body, "html.parser")
    for tag in soup.find_all(UNWANTED_TAGS):
        tag.decompose()
    for tag in list(soup.find_all(True)):
        if tag.attrs is None:
            continue
        classes = " ".join(tag.get("class", []))
        tag_id = tag.get("id", "") or ""
        role = tag.get("role", "") or ""
        if UNWANTED_PATTERNS.search(f"{classes} {tag_id} {role}"):
            if tag.name not in ("body", "html", "article", "main", "section"):
                tag.decompose()
    for tag in list(soup.find_all(True)):
        if tag.name in ("img", "br", "hr", "pre", "code", "table", "td", "th"):
            continue
        if not tag.get_text(strip=True) and not tag.find(["img", "pre", "code", "table", "hr", "br"]):
            tag.decompose()
    return str(soup)


def html_to_markdown(html_body):
    cleaned_html = clean_html(html_body)
    markdown_text = markdownify(cleaned_html, heading_style="ATX", bullets="-")
    lines = [line.rstrip() for line in markdown_text.splitlines()]
    normalized = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", normalized).strip()


def run_scraper():
    validate_target_count(TARGET_ARTICLE_COUNT)
    print(f"Configured target article count: {TARGET_ARTICLE_COUNT}")
    print("Scraping method: Zendesk Help Center API")

    os.makedirs(ARTICLES_DIR, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": "OptiSignsSupportScraper/1.0"})

    seen_ids = set()
    seen_urls = set()
    used_filenames = set()

    discovered_count = 0
    saved_count = 0
    failed_count = 0

    next_url = API_URL
    params = {"per_page": min(100, max(TARGET_ARTICLE_COUNT + 10, 50))}

    while next_url and saved_count < TARGET_ARTICLE_COUNT:
        data = fetch_json_with_retries(session, next_url, params=params)
        params = None
        articles = data.get("articles", [])
        if not articles:
            break

        for article in articles:
            if saved_count >= TARGET_ARTICLE_COUNT:
                break

            discovered_count += 1
            article_id = article.get("id")
            title = (article.get("title") or "").strip()
            html_body = (article.get("body") or "").strip()
            html_url = (article.get("html_url") or "").strip()
            is_draft = bool(article.get("draft", False))

            if is_draft or not article_id or not title or not html_body or not html_url:
                failed_count += 1
                continue

            canonical_url = canonicalize_url(html_url)
            if article_id in seen_ids or canonical_url in seen_urls:
                continue

            try:
                markdown_body = html_to_markdown(html_body)
                if not markdown_body:
                    failed_count += 1
                    continue

                slug = build_slug(html_url, title, article_id)
                filename = f"{slug}.md"
                if filename in used_filenames:
                    filename = f"{slug}-{article_id}.md"

                file_path = os.path.join(ARTICLES_DIR, filename)
                content = f"# {title}\n\nArticle URL: {html_url}\n\n---\n\n{markdown_body}\n"

                with open(file_path, "w", encoding="utf-8") as handle:
                    handle.write(content)

                seen_ids.add(article_id)
                seen_urls.add(canonical_url)
                used_filenames.add(filename)
                saved_count += 1
            except Exception:
                failed_count += 1

        next_url = data.get("next_page")
        if next_url and saved_count < TARGET_ARTICLE_COUNT:
            time.sleep(0.5)

    print(f"Total articles discovered: {discovered_count}")
    print(f"Total unique articles saved: {saved_count}")
    print(f"Total failed or skipped articles: {failed_count}")


if __name__ == "__main__":
    run_scraper()
