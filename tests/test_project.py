import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import requests
from fastapi.testclient import TestClient

from issuematch import activity
from app import app
from pipeline.collect import clean_text, get_issues
from issuematch.recommend import rank, issues
from issuematch.skills import extract_skills


client = TestClient(app)


class TestProject(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "test.db"
        db = patch.object(activity, "connect", lambda: sqlite3.connect(path))
        db.start()
        self.addCleanup(db.stop)
        mode = patch.object(activity, "database", None)
        mode.start()
        self.addCleanup(mode.stop)
        activity.setup()

    def test_skill_names(self):
        self.assertEqual(extract_skills("JavaScript, React.js, JS"), ["JavaScript", "React"])
        self.assertEqual(extract_skills("C/C++, C#"), ["C", "C#", "C++"])
        self.assertEqual(extract_skills("Go to the next page"), [])
        self.assertEqual(extract_skills("https://example.org/python sql@example.com"), [])

    def test_public_collection(self):
        with patch("pipeline.collect.requests.get") as request:
            request.return_value.status_code = 200
            request.return_value.json.return_value = {"incomplete_results": False, "items": []}
            get_issues("language:Python", "2025-01-01")
            query = request.call_args.kwargs["params"]["q"]
            self.assertIn("is:public", query.split())
        self.assertEqual(clean_text("/home/example/code/main.py"), "~/code/main.py")
        self.assertEqual(clean_text("/Users/example/test.js"), "~/test.js")
        self.assertEqual(clean_text(r"C:\Users\example\script.py"), r"~\script.py")

    def test_parse(self):
        for extension in ["txt", "csv", "md"]:
            res = client.post("/parse?extension=" + extension, content="sklearn, postgres, C++")
            self.assertEqual(res.json(), ["C++", "PostgreSQL", "scikit-learn"])
        self.assertEqual(client.post("/parse", content=b"x"*65537).status_code, 413)
        self.assertEqual(client.post("/parse?extension=exe", content=b"file").status_code, 422)
        self.assertEqual(client.post("/parse", content=b"\x00Python").status_code, 422)
        self.assertEqual(client.post("/parse", content=b"\xff").status_code, 422)

    def test_github(self):
        with patch("issuematch.github_profile.requests.get") as request:
            request.return_value.json.return_value = [
                {"fork": False, "topics": ["react"], "language": "JavaScript"},
                {"fork": True, "topics": [], "language": "Python"}
            ]
            self.assertEqual(client.post("/profile",json="example").json(),["JavaScript","React"])
        self.assertEqual(client.post("/profile",json="../other").status_code,422)

    def test_github_errors(self):
        with patch("issuematch.github_profile.requests.get") as request:
            response = requests.Response()
            request.return_value = response
            response.status_code = 404
            self.assertEqual(client.post("/profile", json="example").status_code, 404)
            response.status_code = 429
            self.assertEqual(client.post("/profile", json="example").status_code, 503)
            request.side_effect = requests.Timeout()
            self.assertEqual(client.post("/profile", json="example").status_code, 503)

    def test_catalogue(self):
        self.assertEqual(len(issues), len({row["id"] for row in issues}))
        for row in issues:
            self.assertTrue(row["url"].startswith("https://github.com/"))
            self.assertTrue(row["tags"])

    def test_filters(self):
        for skill in ["Python", "React", "SQL", "C++", "Java"]:
            results = rank([skill])
            self.assertGreater(len(results), 0)
            self.assertLessEqual(len(results), 5)
            repos = [row["repo"] for row in results]
            self.assertTrue(all(repos.count(repo) <= 2 for repo in repos))
            for row in results:
                self.assertEqual(row["matched"], [skill])
                self.assertTrue(row["beginner"])
        self.assertEqual(rank([]), [])
        for row in rank(["Python"], task="Tests", beginner=False):
            self.assertEqual(row["task"], "Tests")

    def test_dismiss(self):
        first = rank(["SQL"])[0]["id"]
        results = rank(["SQL"], skip=[first])
        self.assertNotIn(first, [r["id"] for r in results])

    def test_profile(self):
        for skills in [[], ["Unknown"], ["Python"]*101]:
            self.assertEqual(client.post("/recommend", json={"skills":skills}).status_code,422)
        self.assertEqual(client.get("/").status_code,200)
        self.assertGreater(client.get("/options").json()["total"],0)

    def test_activity(self):
        visitor = str(uuid4())
        issue = issues[0]["id"]
        for action in ["view", "view", "working"]:
            res = client.post("/activity",json={"visitor":visitor,"ids":[issue],"action":action})
            self.assertEqual(res.status_code,200)
        self.assertEqual(activity.counts("other")[issue], (1,1))
        self.assertEqual(activity.counts(visitor), {})
        activity.record(visitor,[issue],"stop")
        self.assertEqual(activity.counts("other")[issue], (1,0))
        activity.record(visitor,[],"forget")
        self.assertEqual(activity.counts("other"), {})

    def test_expiry(self):
        with patch("issuematch.activity.time.time",return_value=1):
            activity.record("one", [1], "working")
        self.assertEqual(activity.counts("two"), {})

    def test_penalty(self):
        first = rank(["Python"])[0]
        results = rank(["Python"], activity={first["id"]:(10,2)})
        self.assertNotEqual(first["id"], results[0]["id"])


if __name__ == "__main__":
    unittest.main()
