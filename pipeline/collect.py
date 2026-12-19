import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests


searches = [
    "language:Python", "language:TypeScript", "language:JavaScript",
    "language:Java", "language:C++", "language:C", "language:Go",
    "language:Rust", "language:C#", "language:Kotlin", "language:Ruby",
    "language:PHP", "language:Dart", "language:Swift", "language:Vue",
    "SQL", "pandas", "scikit-learn", "React", "Docker", "accessibility",
    "FastAPI", "PostgreSQL", "Spring Boot", "machine learning", "pytest"
]


def get_issues(search, since):
    query = 'is:public is:issue is:open archived:false no:assignee is:unlocked '
    query += 'label:"good first issue","help wanted" updated:>=' + since + " " + search
    headers = {"X-GitHub-Api-Version": "2026-03-10"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]

    params = {"q": query, "per_page": 100, "sort": "updated", "order": "desc"}
    for attempt in range(3):
        response = requests.get("https://api.github.com/search/issues", headers=headers,
                                params=params, timeout=40)
        if response.status_code in [403, 429]:
            reset = int(response.headers.get("X-RateLimit-Reset", 0))
            delay = int(response.headers.get("Retry-After", 60))
            time.sleep(max(delay, reset - time.time() + 2))
        elif response.status_code >= 500:
            time.sleep(5 * (attempt + 1))
        else:
            response.raise_for_status()
            page = response.json()
            if not page["incomplete_results"]:
                return page["items"]
            time.sleep(7)
    raise RuntimeError(f"Incomplete GitHub search for {search}")


def hide_home_paths(text):
    home = r"(?:[A-Za-z]:[\\/]+Users[\\/]+|/Users/|/home/)[^\s\\/]+(?=[\\/])"
    return re.sub(home, "~", text, flags=re.I)


def clean_text(text):
    text = re.sub(r"<!--.*?-->|&#\d+;|~~~.*?~~~", " ", text, flags=re.S)
    text = re.sub(r"https?://\S+|\S+@\S+|@\w+|<[^>]+>", " ", text)
    return " ".join(hide_home_paths(text).split())


def collect():
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=90)).date().isoformat()
    rows = []
    for search in searches:
        items = get_issues(search, since)
        print(search, len(items), flush=True)
        for issue in items:
            if "pull_request" in issue:
                continue
            rows.append({
                "id": issue["id"], "repo": issue["repository_url"].split("/repos/")[1],
                "number": issue["number"], "title": clean_text(issue["title"]),
                "description": clean_text(issue["body"] or "")[:1100],
                "labels": [tag["name"].lower() for tag in issue["labels"]],
                "state": issue["state"], "locked": issue["locked"],
                "assigned": bool(issue["assignees"]), "comments": issue["comments"],
                "created": issue["created_at"], "updated": issue["updated_at"],
                "search": search
            })
        time.sleep(7)
    if len(rows) < 100:
        raise RuntimeError("Too few results to replace the last snapshot")
    snapshot = {"collected": datetime.now(timezone.utc).isoformat(), "issues": rows}
    path = Path("data/github.json")
    path.parent.mkdir(exist_ok=True)
    path.with_suffix(".tmp").write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    path.with_suffix(".tmp").replace(path)


if __name__ == "__main__":
    collect()
