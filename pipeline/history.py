import gzip
from pathlib import Path

import requests


def download_history():
    query = Path(__file__).with_name("history.sql").read_text()
    response = requests.get("https://play.clickhouse.com/",
                            params={"user": "play", "query": query}, timeout=120)
    if not response.ok:
        raise RuntimeError(response.text[:500])
    if not response.content.startswith(b'"repo"') or b"DB::Exception" in response.content:
        raise ValueError("Unexpected archive response")
    Path("data").mkdir(exist_ok=True)
    with gzip.open("data/events.csv.gz", "wb") as file:
        file.write(response.content)


if __name__ == "__main__":
    download_history()
