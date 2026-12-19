import csv
from datetime import date

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from issuematch.skills import extract_skills, skills


def read_issues():
    with open("data/issues.csv", encoding="utf-8", newline="") as file:
        issues = list(csv.DictReader(file))
    for issue in issues:
        issue["id"] = int(issue["id"])
        issue["tags"] = issue["tags"].split("|")
        issue["beginner"] = issue["beginner"] == "True"
        issue["comments"] = int(issue["comments"])
        issue["updated"] = issue["updated"][:10]
    return issues


issues = read_issues()
by_id = {issue["id"]: issue for issue in issues}
checked = date.fromisoformat(issues[0]["collected"][:10])
tokens = {skill: "skill" + str(i) for i, skill in enumerate(skills)}
documents = []

for issue in issues:
    title = issue["title"]
    tags = issue["tags"] + extract_skills(title)
    words = " ".join([tokens[tag] for tag in tags] + [tokens[tag] for tag in extract_skills(title)])
    documents.append(f"{title} {title} {issue['description']} {words}")

vectorizer = TfidfVectorizer(sublinear_tf=True, max_features=25000)
matrix = vectorizer.fit_transform(documents)
queries = vectorizer.transform([skill + " " + tokens[skill] for skill in skills])
similarity = cosine_similarity(queries, matrix)
matches = dict(zip(skills, similarity))


def rank(profile, task="Any", beginner=True, skip=(), activity=None, method="text"):
    if not profile:
        return []
    active = set(profile)
    activity = activity or {}
    ranked = []
    for i, issue in enumerate(issues):
        if issue["id"] in skip or (beginner and not issue["beginner"]):
            continue
        if task != "Any" and issue["task"] != task:
            continue
        common = active.intersection(issue["tags"])
        if not common:
            continue

        relevance = max(matches[skill][i] for skill in common)
        coverage = len(common) / len(issue["tags"])
        age = (checked - date.fromisoformat(issue["updated"])).days
        freshness = 0.5 ** (age / 30)
        views, working = activity.get(issue["id"], (0, 0))
        penalty = min(views * 0.015, 0.12) + min(working * 0.15, 0.30)
        score = relevance
        if method == "combined":
            score = 0.55 * relevance + 0.15 * coverage + 0.10 * freshness
        if method == "recent":
            score = freshness
        score -= penalty

        result = {
            "id": issue["id"], "repo": issue["repo"], "title": issue["title"],
            "url": issue["url"], "task": issue["task"], "updated": issue["updated"],
            "beginner": issue["beginner"], "comments": issue["comments"],
            "matched": sorted(common), "other": sorted(set(issue["tags"]) - common),
            "working": working, "score": round(score, 5)
        }
        ranked.append(result)

    ranked.sort(key=lambda issue: (-issue["score"], issue["id"]))
    results = []
    counts = {}
    for issue in ranked:
        repo = issue["repo"]
        if counts.get(repo, 0) < 2:
            results.append(issue)
            counts[repo] = counts.get(repo, 0) + 1
        if len(results) == 5:
            break
    return results
