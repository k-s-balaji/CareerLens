"""Database cache, job site client and the FastAPI app (fake job site, fake embeddings)."""
import numpy as np
import pandas as pd
import pytest
import requests
from fastapi.testclient import TestClient

from app import analysis, database, embedder, jobs_api, main, settings

RESUME = b"Skills: python, sql, pandas, excel. Built dashboards."


def test_saved_jobs_history_and_embedding_cache(tmp_path, monkeypatch):
    db = str(tmp_path / "t.db")
    job = {"id": "j1", "title": "Data Analyst", "company": "A", "description": "d", "link": "l", "tags": "x"}
    database.save_jobs(db, "Data Analyst", [job])
    assert database.get_saved_jobs(db, "data analyst") == [job]  # role names are case-insensitive
    assert database.get_saved_jobs(db, "data analyst", max_age_hours=0) == []  # expired
    database.save_analysis(db, ["data analyst"], ["python"], {"Apply Now": 2, "Quick Upskill": 1, "Long-Term Target": 3})
    saved = database.list_analyses(db)[0]
    assert (saved["jobs_checked"], saved["good_fit"]) == (6, 2)
    database.save_embeddings(db, [("j1", "hash1", np.array([1.0, 0.0]))])
    assert "j1" in database.get_embeddings(db, {"j1": "hash1"})
    assert database.get_embeddings(db, {"j1": "other-hash"}) == {}  # text changed, so vector is not reused
    embedded = []
    real = embedder.embed_documents
    monkeypatch.setattr(embedder, "embed_documents", lambda texts, *a: embedded.append(len(texts)) or real(texts))
    jobs = pd.DataFrame({"id": ["a", "b"], "text": ["python pandas", "sql tableau"]})
    analysis.job_vectors_for(jobs, db)
    analysis.job_vectors_for(jobs, db)  # everything cached
    jobs.loc[1, "text"] = "sql power bi"
    analysis.job_vectors_for(jobs, db)  # only the changed job is re-embedded
    assert embedded == [2, 1]


class Reply:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self.body, self.headers = status, body or {}, headers or {}

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def test_job_site_client_retries_and_reports_partial_loads(monkeypatch):
    queue = []

    def fake_get(url, **kwargs):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(jobs_api.requests, "get", fake_get)
    monkeypatch.setattr(jobs_api.time, "sleep", lambda s: None)
    raw = {"title": "ML Engineer", "companyName": "X", "guid": "g1", "applicationLink": "http://l", "categories": ["AI"]}

    queue[:] = [Reply(429, headers={"Retry-After": "1"}), Reply(body={"jobs": [raw]})]
    assert jobs_api.get_page("ml", 1) == [raw]  # waited out the rate limit, then succeeded
    assert jobs_api.simplify_job(raw) == {"id": "g1", "title": "ML Engineer", "company": "X", "description": "",
                                          "link": "http://l", "tags": "AI"}

    queue[:] = [Reply(body={"jobs": [raw]}), requests.ConnectionError("down")]
    jobs, complete = jobs_api.fetch_jobs("ml", max_pages=3)
    assert len(jobs) == 1 and complete is False  # page 2 failed, so keep page 1 but flag it

    queue[:] = [requests.ConnectionError("down")]
    with pytest.raises(requests.RequestException):  # nothing loaded, so the error is raised
        jobs_api.fetch_jobs("ml")


@pytest.fixture
def world(tmp_path, monkeypatch):
    state = {"calls": [], "jobs": [
        {"id": f"job{i}", "title": "Data Analyst", "company": f"Co{i}", "link": f"https://x.com/{i}",
         "description": "We need python sql tableau excel and power bi."} for i in range(6)], "error": None}

    def fake_fetch(role, max_pages=None):
        state["calls"].append(role)
        if state["error"]:
            raise state["error"]
        return state["jobs"], True

    monkeypatch.setattr(settings, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(main, "fetch_jobs", fake_fetch)
    state["client"] = TestClient(main.app)
    return state


def analyze(client, roles="data analyst", name="resume.txt", data=RESUME, refresh=False):
    form = {"roles": roles, "refresh": str(refresh).lower()}
    return client.post("/analyze", files={"resume": (name, data)}, data=form)


def test_analyze_with_typed_roles_and_job_cache(world):
    client = world["client"]
    assert analyze(client, roles="data analyst, Data Analyst", refresh=True).status_code == 200
    assert world["calls"] == ["data analyst"]  # a role typed twice is loaded once
    body = analyze(client).json()
    assert world["calls"] == ["data analyst"]  # second run reads the saved jobs, no new fetch
    assert body["search_mode"] == "roles" and "python" in body["resume_skills"]
    assert len(body["jobs"]) == body["jobs_checked"] == 6 and sum(body["counts"].values()) == 6
    assert body["learning_plan"] and body["jobs"][0]["missing"] is not None
    assert client.get("/history").json()[0]["jobs_checked"] == 6
    assert "python" in client.post("/resume-skills", files={"resume": ("r.txt", RESUME)}).json()["resume_skills"]


def test_analyze_without_roles_searches_by_resume_skills(world):
    body = analyze(world["client"], roles="").json()
    assert body["search_mode"] == "skills"
    assert body["search_skills"] == ["pandas", "excel"]  # python and sql are too common to search with
    assert world["calls"] == ["pandas", "excel"] and len(body["jobs"]) == 6  # same jobs from 2 searches, listed once


def test_analyze_error_handling(world):
    client = world["client"]
    assert analyze(client, name="resume.docx").status_code == 400  # only PDF or TXT
    assert analyze(client, data=b"   ").status_code == 400  # no text
    assert analyze(client, data=b"x" * (settings.MAX_RESUME_BYTES + 1)).status_code == 413
    world["jobs"] = []
    assert analyze(client).status_code == 404
    world["error"] = requests.ConnectionError("down")
    assert analyze(client, roles="other role").status_code == 502
