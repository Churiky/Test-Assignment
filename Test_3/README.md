# Daily OptiSigns Article Sync

This job keeps the Gemini File Search Store in sync with OptiSigns support articles without re-uploading unchanged pages every day.

## 1. Setup

1. Install Python dependencies from the project root:
   ```bash
   pip install -r Test_1/requirements.txt python-dotenv google-genai
   ```
2. Create a `.env` file at the project root (see `Test_3/.env.sample`) and set your key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```

## 2. Run Locally

From the project root:

```bash
python Test_3/main.py
```

The script scrapes `support.optisigns.com`, hashes each Markdown file with SHA-256, compares against `Test_3/article_state.json`, replaces any updated document in the store, uploads only new or changed articles, and prints the sync summary before exiting.

## 3. Build and Run with Docker

From the project root:

```bash
docker build -f Test_3/Dockerfile -t daily-article-sync .
docker run --rm -e GEMINI_API_KEY=<YOUR_KEY> -v "${PWD}/Test_3:/app/Test_3" daily-article-sync
```

`.env` is excluded via `.dockerignore` and never baked into the image. Mounting `Test_3` preserves `Test_3/article_state.json` across runs.

## 4. How the Daily Job Works

`.github/workflows/daily_job.yml` runs on `ubuntu-latest` once a day at **09:00 Asia/Ho_Chi_Minh (UTC+7)** using the UTC cron `0 2 * * *` (GitHub Actions schedules run in UTC and may start a few minutes late under load). You can also trigger it manually from the Actions tab via `workflow_dispatch`.

Each run builds the Docker image, executes `Test_3/main.py` once using `secrets.GEMINI_API_KEY`, and commits any changes to `Test_3/article_state.json` back to `main`.

## 5. Logs & Last Run

- **Job logs**: https://github.com/Churiky/Test-Assignment/actions
- **Synced state**: [article_state.json](article_state.json) (not yet triggered in GitHub Actions; link to the first run log can be added after the initial manual dispatch).

## 6. Assistant Screenshot

Pending manual addition: no Part 2 assistant screenshot file exists in the repository yet. Add your screenshot showing a sample answer with cited URLs here once captured.
