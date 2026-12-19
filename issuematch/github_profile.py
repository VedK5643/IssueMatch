import re
import requests

from issuematch.skills import extract_skills


def public_skills(handle):
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,39}", handle):
        raise ValueError("Enter a GitHub username without the URL.")
    url = f"https://api.github.com/users/{handle}/repos"
    response = requests.get(url, params={"sort": "pushed", "per_page": 30}, timeout=8)
    response.raise_for_status()
    terms = []
    for repo in response.json():
        if not repo["fork"]:
            terms.append(repo["language"] or "")
            terms.extend(repo.get("topics", []))
    return extract_skills(", ".join(terms))
