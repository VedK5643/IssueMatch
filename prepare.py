import json
import re
from pathlib import Path

import pandas as pd

from issuematch.skills import extract_skills


def task_type(text):
    if re.search(r"\b(docs?|documentation|readme|tutorial|typo|guide)\b", text):
        return "Docs"
    if re.search(r"\b(test|tests|testing|coverage|unit test)\b", text):
        return "Tests"
    if re.search(r"\b(bug|error|fix|crash|incorrect|broken)\b", text):
        return "Bug"
    return "Feature"


def prepare(snapshot):
    issues = pd.DataFrame(snapshot["issues"])
    issues = issues.drop_duplicates("id", keep="last").copy()
    issues["updated"] = pd.to_datetime(issues["updated"], utc=True)
    collected = pd.Timestamp(snapshot["collected"])
    age = (collected - issues["updated"]).dt.days
    available = (issues["state"] == "open") & ~issues["locked"] & ~issues["assigned"]
    issues = issues[available & age.between(0, 89)].copy()

    issues["labels"] = issues["labels"].str.join("|")
    issues["beginner"] = issues["labels"].str.split("|").map(lambda labels: "good first issue" in labels)
    blocked = r"blocked|duplicate|wontfix|won't fix|do not work|in progress|claimed|invalid|stale|unapproved|security|bounty"
    issues = issues[~issues["labels"].str.contains(blocked)].copy()

    context = issues["repo"] + " " + issues["title"] + " " + issues["description"] + " " + issues["labels"]
    excluded = r"gambl|sportsbook|casino|betting|poker|alcohol|tobacco|vaping|adult content|porn|malware|exploit|ransomware|phishing|vulnerabilit|cryptanal|crypto|wallet|bitcoin|blockchain|defi\b|stellar wave|bounty|nsfw|hack account"
    excluded += r"|osint|basedrecon|trading|nmap|reconnaissance|liquor|beer|alcohol|sexual|nude|cve-|malicious|pentest|solana|ethereum|wager|cocktail|vape|pump-fun|packetlens|btc-ticker|drug.discovery|/crypto"
    excluded += r"|\b(?:bet|bets|lottery|cigarette|cannabis|marijuana|blackjack|firearms|rifle|ransomware|weapon|guns|adult|casino|poker|winery|whisky|vodka|gamble|cigar|vape|brewing)\b"
    issues = issues[~context.str.contains(excluded, case=False)].copy()

    summary = issues["title"] + " " + issues["labels"]
    issues["task"] = summary.str.lower().map(task_type)
    evidence = summary + " " + issues["description"]
    evidence = evidence.str.replace("/java/", "/", regex=False)
    evidence = evidence.str.replace(r"\.(kt|tsx|jsx|cpp|py|rs)\b", lambda m: suffixes[m.group()], regex=True)
    issues["tags"] = evidence.map(extract_skills)
    issues["tags"] = issues["tags"].map(relevant_tags)
    issues = issues[issues["tags"] != ""].copy()
    issues["collected"] = collected.isoformat()
    issues["url"] = "https://github.com/" + issues["repo"] + "/issues/" + issues["number"].astype(str)
    return issues.drop(columns=["search", "state", "locked", "assigned"])


suffixes = {".kt": " Kotlin ", ".tsx": " TypeScript React ", ".jsx": " React ",
            ".cpp": " C++ ", ".py": " Python ", ".rs": " Rust "}


def relevant_tags(tags):
    incidental = {"Git", "GitHub", "Regression", "Classification", "Statistics", "Testing", "Bash"}
    if "Machine Learning" in tags or "scikit-learn" in tags:
        incidental -= {"Regression", "Classification", "Statistics"}
    return "|".join(tag for tag in tags if tag not in incidental)


if __name__ == "__main__":
    snapshot = json.loads(Path("data/github.json").read_text(encoding="utf-8"))
    issues = prepare(snapshot)
    if len(issues) < 50:
        raise ValueError("Check the new data before publishing")
    issues.to_csv("data/issues.tmp", index=False)
    Path("data/issues.tmp").replace("data/issues.csv")
    print(f"{len(issues)} issues across {issues.repo.nunique()} repositories")
