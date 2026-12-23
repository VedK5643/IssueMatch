import os
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

import requests
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from issuematch import activity
from issuematch.github_profile import public_skills
from issuematch.recommend import rank, by_id, issues
from issuematch.skills import skills, extract_skills, read_upload

app = FastAPI(title="IssueMatch")
app.mount("/static", StaticFiles(directory="static"), name="static")
activity.setup()


class Profile(BaseModel):
    skills: list[str] = Field(min_length=1, max_length=100)
    beginner: bool = True
    task: Literal["Any", "Docs", "Tests", "Bug", "Feature"] = "Any"
    skip: list[int] = Field(default_factory=list, max_length=100)
    visitor: UUID | None = None


class Event(BaseModel):
    visitor: UUID
    ids: list[int] = Field(max_length=5)
    action: Literal["view", "working", "stop", "forget", "useful", "unsuitable"]


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.get("/health")
@app.head("/health")
async def health():
    return {"status": "ok"}


@app.get("/options")
def options():
    collected = datetime.fromisoformat(issues[0]["collected"])
    age = datetime.now(timezone.utc) - collected
    return {
        "skills": skills, "total": len(issues),
        "repos": len({issue["repo"] for issue in issues}),
        "collected": collected, "stale": age.days >= 3,
        "pdf": not os.getenv("RENDER")
    }


@app.post("/parse")
async def parse(request: Request, extension: str = "txt"):
    if extension == "pdf" and (os.getenv("RENDER") or request.client.host not in ["127.0.0.1", "::1", "testclient"]):
        raise HTTPException(403, "PDF import is local only. Paste your skills instead.")

    limit = 2097152 if extension == "pdf" else 65536
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > limit:
            raise HTTPException(413, "Upload a smaller file or paste the skill list.")
        content.extend(chunk)
    try:
        text = read_upload(content, extension)
    except ValueError as error:
        raise HTTPException(422, str(error))
    return extract_skills(text)


@app.post("/profile")
def profile(handle: str = Body()):
    try:
        return public_skills(handle)
    except requests.RequestException as error:
        if error.response is not None and error.response.status_code == 404:
            raise HTTPException(404, "GitHub username not found.")
        raise HTTPException(503, "GitHub is unavailable. Try again later or paste your skills.")
    except ValueError as error:
        raise HTTPException(422, str(error))


@app.post("/recommend")
def recommend(profile: Profile):
    if not set(profile.skills).issubset(skills):
        raise HTTPException(422, "Choose skills from the list.")
    recent = activity.counts(str(profile.visitor or ""))
    return rank(profile.skills, profile.task, profile.beginner, profile.skip, recent)


@app.post("/activity")
def update(event: Event):
    if not set(event.ids).issubset(by_id):
        raise HTTPException(404, "Issue not found.")
    activity.record(str(event.visitor), event.ids, event.action)
    return {"saved": True}


@app.get("/saved")
def saved(ids: str = ""):
    selected = [int(item) for item in ids.split(",")[:100] if item.isdecimal() and len(item) <= 18]
    return [by_id[i] for i in selected if i in by_id]
