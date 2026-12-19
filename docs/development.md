# Working on IssueMatch

Run the commands from the repository root. The examples use PowerShell.

## Run locally

Use Python 3.12 or 3.13. Open a terminal in the folder containing `app.py`. On Windows, run these commands with your Python installation.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app
```

Open [IssueMatch](http://127.0.0.1:8000) or the [FastAPI docs](http://127.0.0.1:8000/docs). Press Ctrl+C to stop. If you already have the packages in an active environment, run `python -m uvicorn app:app` directly.

The included data works offline. GitHub profile import, opening an issue and collecting new data require internet access. No GitHub account is needed to try the app.

## Try a search

1. Start with the example profile or click **Import skills**. Paste a list such as `React, JavaScript, Java, Spring Boot, PostgreSQL`.
2. Remove incorrect suggestions. Click React to focus on it, then choose **Find matches**. Click React again to return to the full list.
3. Try the Tests or Docs filter. Clear **Good first issues only** to include help-wanted issues.
4. Read the issue on GitHub. Someone may have started work without being assigned. Use the bookmark for a shortlist or **Dismiss** to get a different suggestion.

The site processes uploads in memory. Use trusted files only. Local PDF input supports up to five text pages and 2 MiB. Use paste or UTF-8 TXT, MD or CSV up to 64 KiB for scanned documents or a hosted demo. GitHub import reads languages and topics from non-forks in the 30 most recently pushed public repositories. The parser suggests skills, and you decide which to keep.

## Where to look

| Folder | Contents |
| --- | --- |
| [issuematch](../issuematch/) | Skill parsing, GitHub profile import, ranking and activity tracking |
| [pipeline](../pipeline/) | GitHub collection, data preparation and historical SQL |
| [static](../static/) | HTML, CSS and JavaScript |
| [notebooks](../notebooks/) | The nine analysis and evaluation notebooks |
| [data](../data/) and [models](../models/) | Snapshots, labels, scores and the offline classifier |
| [tests](../tests/) | Unit and API tests |

## How it works

- `pipeline/collect.py` queries the [GitHub issue search API](https://docs.github.com/en/rest/search/search#search-issues-and-pull-requests). It takes up to 100 recent records for each of 26 searches. Results overlap, and popular projects can be overrepresented.
- `pipeline/prepare.py` deduplicates, screens labels and availability, estimates task type and extracts skills from issue text. `issuematch/skills.py` reads `issuematch/skills.txt`. Each line holds a display name followed by optional aliases separated with a vertical bar.
- `issuematch/recommend.py` builds a sparse TF-IDF index once at startup. It ranks eligible issues by the best cosine similarity among matched skill queries. An unrelated skill cannot dilute the best match. Each repository gets at most two places.
- `issuematch/activity.py` keeps optional activity in SQLite. Set `DATABASE_URL` to a PostgreSQL connection string to share it across processes. Use a dedicated empty database or schema and keep the connection string out of source control.
- `app.py` validates requests and passes them to these functions. The HTML, CSS and JavaScript live in `static/`. The site never writes to a GitHub issue.

### Shared activity

Saves and dismissals stay in your browser. If you opt in, the app records the issue ID, action, time and a random browser ID. A displayed result counts once per browser over 24 hours. Marking work in progress counts for 48 hours or until you stop. Expired data is removed on the next search. Turning sharing off deletes your records. Clearing browser storage first loses the identifier used for deletion.

Other visitors' activity lowers a score by up to 0.12 for views and 0.30 for work in progress. Everyone can still see the same issue. This pilot has no account verification or exclusive reservations.

## Notebooks and tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m jupyterlab
```

Run notebooks 01–09 in order using the same environment. Start in the project root or the notebooks folder. Notebook 01 uses the supplied snapshot by default. Keep a copy before refreshing if you want to reproduce the original scores. See [the evaluation notes](evaluation.md) for the decisions and evaluation.

## Refresh the data

Install the development packages first. Stop the server and keep a copy of the original snapshot for evaluation.

```powershell
.\.venv\Scripts\python.exe -m pipeline.collect
.\.venv\Scripts\python.exe -m pipeline.prepare
.\.venv\Scripts\python.exe -m uvicorn app:app
```

The collector spaces requests and respects GitHub's retry limits. A run takes several minutes. An optional `GITHUB_TOKEN` is read from the environment. A failed search leaves the previous raw file in place. Preparation writes the new CSV only after checking its size. The server loads the index on startup. After three days the UI warns about age and pauses new shared activity.

The collector searches public repositories only and masks common home folder paths in issue excerpts. Review new snapshots before publishing them. Public issues can contain personal information or logs that the filters miss.

### Daily GitHub Actions run

GitHub schedules **Refresh issue sample** for 03:17 UTC (08:47 IST) each day. Set the repository variable `DAILY_CATALOGUE` to `yes` to enable collection or `no` to pause it. You can always use **Run workflow** to start a manual run.

The workflow has read-only access. To publish a refresh, open **Actions → Refresh issue sample**, choose a successful run and download **catalogue** within two days. Extract and review `issues.csv`, replace `data/issues.csv`, then commit and push to `main`. If Render auto-deploy is off, choose **Manual Deploy → Deploy latest commit**. The app rebuilds its search index at startup.

Review the ranking labels before using them to evaluate a new catalogue.

## Data and hosting

The catalogue contains public issue titles, labels and shortened text from [GitHub](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms). Follow each issue link for context and attribution. Links, task categories and language matches can be wrong. Inspect the contributing instructions and code before working on any external project.

The separate activity experiment uses [ClickHouse's GitHub events dataset](https://clickhouse.com/demos/explore-github-with-clickhouse-powered-real-time-analytics). The exact query is in `pipeline/history.sql`. Run `python -m pipeline.history` to request it again. Coverage varies over time. The experiment does not affect live ranks.

## Manual Render deployment

Create a [Render web service](https://render.com/docs/deploy-fastapi) from the IssueMatch repository. FastAPI serves the frontend and API together.

| Setting | Value |
| --- | --- |
| Branch | `main` |
| Root directory | Leave blank |
| Runtime | Python 3 |
| Instance type | Free |
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn app:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/options` |
| Environment variables | `PYTHON_VERSION=3.12.10` and `OPENBLAS_NUM_THREADS=1` |

Deploy the service and try a search on its public URL. PDF upload is disabled on Render. Local SQLite activity can disappear on restart. For persistent shared activity, set `DATABASE_URL` to a private PostgreSQL connection string in Render.

Review [Render's free service limits](https://render.com/docs/free). Before opening the demo to a larger audience, add rate limits, protect the anonymous activity endpoint and monitor catalogue updates.
