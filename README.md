# OptiBot — OptiSigns Support Assistant & Daily Sync

OptiBot answers OptiSigns customer questions using official Help Center articles and includes source URL citations in every reply.

## Project Structure

- `Test_1/`: Scrapes OptiSigns support articles and converts HTML into clean Markdown.
- `Test_2/`: Uploads Markdown documents to the Gemini File Search Store via the API.
- `Test_3/`: Runs the daily scraper pipeline, SHA-256 change detection, and incremental Vector Store sync.
- `assets/`: Project demonstration screenshots.
- `.github/workflows/`: Daily GitHub Actions workflow.

## Technologies

Python, Requests, BeautifulSoup, Markdownify, Google Gemini API (`google-genai`), Docker, and GitHub Actions.

## Setup

Install dependencies from the project root:

```bash
pip install -r Test_1/requirements.txt python-dotenv google-genai
```

Create a root `.env` file from `.env.example` and add your Gemini API key (and optionally an existing File Search Store ID):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_FILE_SEARCH_STORE_ID=
```

If `GEMINI_FILE_SEARCH_STORE_ID` is left empty, the first run creates a new File Search Store automatically and saves its ID to `Test_2/store_config.json` for reuse. Never commit `.env` or expose API credentials.

## Running Locally

Run the daily sync pipeline:

```bash
python Test_3/main.py
```

The script scrapes the articles, checks for content changes, uploads only what changed, and updates the local state file.

To build and run with Docker from the project root:

```powershell
docker build -f Test_3/Dockerfile -t daily-article-sync .
docker run --rm --env-file .env -v "${PWD}/Test_3:/app/Test_3" daily-article-sync
```

## Daily Job Deployment

GitHub Actions runs the Daily Article Sync workflow every day at 09:00 Vietnam time (UTC+7), using the UTC cron schedule `0 2 * * *`, and also supports manual runs.

The scraper checks up to 50 published articles and compares SHA-256 hashes alongside canonical article URLs to spot changes:

- **Added**: Newly discovered articles.
- **Updated**: Existing articles with changed content.
- **Skipped**: Unchanged articles.

Only new and updated documents go to the Gemini File Search Store. The sync state lives in [`Test_3/article_state.json`](Test_3/article_state.json).

- **Source:** [OptiSigns Help Center](https://support.optisigns.com/)
- **Repository:** [GitHub Repository](https://github.com/Churiky/Test-Assignment)
- **Daily Job Logs:** [GitHub Actions](https://github.com/Churiky/Test-Assignment/actions)

## OptiBot Assistant Demo

![OptiBot answering a support question with citations](assets/optibot-demo.png)

## Daily Job Execution

![GitHub Actions Daily Article Sync successful execution](assets/daily-job-succes.png)

![GitHub Actions Daily Article Sync execution logs](assets/daily-job-logs.png)
