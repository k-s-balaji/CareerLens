import pytest
import requests

from app import jobs_api


class FakeReply:
    def __init__(self, status_code=200, body=None, headers=None):
        self.status_code = status_code
        self.body = body if body is not None else {"jobs": []}
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError("status " + str(self.status_code))

    def json(self):
        return self.body


def test_simplify_job_picks_the_right_fields():
    raw = {"guid": "g1", "title": "Data Analyst", "companyName": "Acme", "excerpt": "sql", "applicationLink": "https://x.com"}
    job = jobs_api.simplify_job(raw)
    assert job == {"id": "g1", "title": "Data Analyst", "company": "Acme", "description": "sql", "link": "https://x.com", "tags": ""}


def test_simplify_job_keeps_the_himalayas_tags():
    job = jobs_api.simplify_job({"title": "Data Analyst", "categories": ["Python-Developer", "Machine-Learning"]})
    assert job["tags"] == "Python-Developer|Machine-Learning"


def test_simplify_job_makes_an_id_when_missing():
    job = jobs_api.simplify_job({"title": "Data Analyst", "companyName": "Acme"})
    assert job["id"] == "Data Analyst-Acme"


def test_fetch_jobs_stops_at_the_first_empty_page(monkeypatch):
    pages = {1: [{"guid": "a", "title": "One"}, {"guid": "b", "title": "Two"}], 2: [{"guid": "c", "title": "Three"}]}
    asked = []

    def fake_get_page(keyword, page):
        asked.append(page)
        return pages.get(page, [])

    monkeypatch.setattr(jobs_api, "get_page", fake_get_page)
    monkeypatch.setattr(jobs_api.time, "sleep", lambda seconds: None)

    jobs, complete = jobs_api.fetch_jobs("anything", max_pages=10)
    assert [job["id"] for job in jobs] == ["a", "b", "c"]
    assert complete is True
    assert asked == [1, 2, 3]


def test_fetch_jobs_keeps_loaded_pages_when_a_later_page_fails(monkeypatch):
    def fake_get_page(keyword, page):
        if page == 3:
            raise requests.ConnectionError("down")
        return [{"guid": "p" + str(page), "title": "Job"}]

    monkeypatch.setattr(jobs_api, "get_page", fake_get_page)
    monkeypatch.setattr(jobs_api.time, "sleep", lambda seconds: None)

    jobs, complete = jobs_api.fetch_jobs("anything", max_pages=10)
    assert [job["id"] for job in jobs] == ["p1", "p2"]
    assert complete is False


def test_fetch_jobs_raises_when_the_first_page_fails(monkeypatch):
    def fake_get_page(keyword, page):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(jobs_api, "get_page", fake_get_page)
    with pytest.raises(requests.RequestException):
        jobs_api.fetch_jobs("anything")


def test_get_page_raises_on_a_server_error(monkeypatch):
    monkeypatch.setattr(jobs_api.requests, "get", lambda *args, **kwargs: FakeReply(500))
    with pytest.raises(requests.HTTPError):
        jobs_api.get_page("data analyst", 1)


def test_get_page_treats_404_as_no_more_jobs(monkeypatch):
    monkeypatch.setattr(jobs_api.requests, "get", lambda *args, **kwargs: FakeReply(404))
    assert jobs_api.get_page("data analyst", 99) == []


def test_get_page_gives_up_after_too_many_rate_limits(monkeypatch):
    monkeypatch.setattr(jobs_api.requests, "get", lambda *args, **kwargs: FakeReply(429, headers={"Retry-After": "0"}))
    monkeypatch.setattr(jobs_api.time, "sleep", lambda seconds: None)
    with pytest.raises(requests.HTTPError):
        jobs_api.get_page("data analyst", 1)


def test_get_page_returns_the_jobs(monkeypatch):
    reply = FakeReply(200, {"jobs": [{"title": "One"}]})
    monkeypatch.setattr(jobs_api.requests, "get", lambda *args, **kwargs: reply)
    assert jobs_api.get_page("data analyst", 1) == [{"title": "One"}]
