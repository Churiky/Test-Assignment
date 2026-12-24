import os
import glob
import time
from dotenv import load_dotenv
from google import genai

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(os.path.dirname(BASE_DIR), ".env"), override=True)
STORE_ID = "fileSearchStores/optibotknowledgebase-8hqjchmy1u4n"


def upload_single_file(client, filepath, store_id=STORE_ID, poll_interval=2, max_wait_seconds=120):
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

    ARTICLES_PATTERN = os.path.join(os.path.dirname(BASE_DIR), "Test_1", "Articles", "*.md")

    md_files = sorted(glob.glob(ARTICLES_PATTERN))
    print(f"Tìm thấy {len(md_files)} file trong '{ARTICLES_PATTERN}'. Bắt đầu upload...")

    for idx, filepath in enumerate(md_files, 1):
        filename = os.path.basename(filepath)
        upload_single_file(client, filepath, STORE_ID)
        print(f"[{idx}/{len(md_files)}] Đã upload & embed: {filename}")
        time.sleep(2)

    print("Hoàn tất nạp Vector Store!")
