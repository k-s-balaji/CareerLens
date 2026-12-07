import pytest
from fastapi.testclient import TestClient

from app import database, main, settings

RESUME = b"Skills: python, sql, pandas, excel. Built dashboards."


def make_jobs(count=6):
    return [
        {
            "id": "job" + str(i),
            "title": "Data Analyst",
            "company": "Company" + str(i),
            "description": "We need python sql tableau excel and power bi.",
            "link": "https://example.com/" + str(i),
        }
        for i in range(count)
    ]


@pytest.fixture
def calls():
    return []


@pytest.fixture
def client(tmp_path, monkeypatch, calls):
    def fake_fetch(role, max_pages=None):
        calls.append(role)
        return make_jobs(), True

    monkeypatch.setattr(settings, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "fetch_jobs", fake_fetch)
    return TestClient(main.app)


def send_resume(client, roles="data analyst", resume=RESUME, refresh=False):
    data = {"roles": roles}
    if refresh:
        data["refresh"] = "true"
    return client.post("/analyze", files={"resume": ("resume.txt", resume)}, data=data)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_analyze_gives_one_list_of_jobs_and_a_plan(client):
    reply = send_resume(client)
    assert reply.status_code == 200
    body = reply.json()
    # there is no "resume" section and no "preferred" section any more
    for old_key in ["resume", "preferred", "groups", "resume_roles", "preferred_roles"]:
        assert old_key not in body
    assert "python" in body["resume_skills"]
    assert len(body["jobs"]) == 6
    assert body["jobs_checked"] == 6
    assert sum(body["counts"].values()) == 6
    assert len(body["learning_plan"]) > 0
    assert body["search_mode"] == "roles"
    assert body["roles"] == ["data analyst"]


def test_empty_resume_is_rejected(client):
    reply = client.post("/analyze", files={"resume": ("resume.txt", b"   ")}, data={"roles": "data analyst"})
    assert reply.status_code == 400


def test_typed_roles_are_the_only_ones_searched(client, calls):
    reply = send_resume(client, roles="data analyst, python developer")
    assert reply.status_code == 200
    assert calls == ["data analyst", "python developer"]


def test_a_role_typed_twice_is_loaded_once(client, calls):
    send_resume(client, roles="data analyst, Data Analyst")
    assert calls == ["data analyst"]


def test_empty_roles_box_searches_with_the_resume_skills(client, calls):
    reply = send_resume(client, roles="")
    body = reply.json()
    assert reply.status_code == 200
    assert body["search_mode"] == "skills"
    assert body["roles"] == []
    # python and sql are common, so the search uses the other skills, in the order of the resume
    assert body["search_skills"] == ["pandas", "excel"]
    assert calls == ["pandas", "excel"]
    # the same jobs came from two searches, and each job is listed once
    assert len(body["jobs"]) == 6


def test_skill_searches_read_two_pages(client, monkeypatch):
    pages = []

    def fake_fetch(role, max_pages=None):
        pages.append(max_pages)
        return make_jobs(), True

    monkeypatch.setattr(main, "fetch_jobs", fake_fetch)
    send_resume(client, roles="")
    assert pages == [settings.SKILL_SEARCH_PAGES, settings.SKILL_SEARCH_PAGES]
    assert settings.SKILL_SEARCH_PAGES == 2


def test_every_skill_is_searched_there_is_no_limit(client, calls):
    resume = (
        b"Skills: pandas, numpy, scipy, matplotlib, seaborn, tableau, excel, power bi, spark, kafka, "
        b"airflow, flask, fastapi, mysql"
    )
    body = send_resume(client, roles="", resume=resume).json()
    assert len(calls) >= 14
    assert calls == body["search_skills"]
    assert calls[:3] == ["pandas", "numpy", "scipy"]


def test_only_common_skills_are_used_when_there_are_no_others(client, calls):
    send_resume(client, roles="", resume=b"Skills: python, sql, git.")
    assert calls == ["python", "sql", "git"]


def test_skill_searches_are_saved_under_their_own_key(client, calls):
    send_resume(client, roles="")
    first = len(calls)
    assert first == 2
    saved = database.get_saved_jobs(settings.DB_PATH, "skill:pandas")
    assert len(saved) == 6
    # a role search with the same word is not mixed with the skill search
    assert database.get_saved_jobs(settings.DB_PATH, "pandas") == []
    # the same resume again uses the saved searches
    send_resume(client, roles="")
    assert len(calls) == first


def test_fresh_jobs_option_searches_the_skills_again(client, calls):
    send_resume(client, roles="")
    send_resume(client, roles="", refresh=True)
    assert len(calls) == 4


def test_a_failed_skill_search_is_skipped_and_the_others_go_on(client, monkeypatch, calls):
    def fetch(role, max_pages=None):
        calls.append(role)
        if role == "pandas":
            raise main.requests.RequestException("down")
        return make_jobs(), True

    monkeypatch.setattr(main, "fetch_jobs", fetch)
    reply = send_resume(client, roles="")
    body = reply.json()
    assert reply.status_code == 200
    assert calls == ["pandas", "excel"]
    assert len(body["jobs"]) == 6
    assert any("pandas" in note for note in body["notes"])


def test_every_skill_search_failing_is_a_bad_gateway(client, monkeypatch):
    def broken_fetch(role, max_pages=None):
        raise main.requests.RequestException("down")

    monkeypatch.setattr(main, "fetch_jobs", broken_fetch)
    assert send_resume(client, roles="").status_code == 502


def test_no_jobs_from_skills_asks_the_user_to_type_a_role(client, monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: ([], True))
    reply = send_resume(client, roles="")
    assert reply.status_code == 404
    assert "type a role" in reply.json()["detail"].lower()


def test_a_resume_without_known_skills_asks_the_user_to_type_a_role(client, calls):
    reply = send_resume(client, roles="", resume=b"I like walking and cooking.")
    assert reply.status_code == 404
    assert "type a role" in reply.json()["detail"].lower()
    assert calls == []


def test_few_jobs_from_skills_say_so_and_ask_for_a_role(client):
    body = send_resume(client, roles="").json()
    assert len(body["jobs"]) < settings.FEW_JOBS
    assert any("type a role" in note.lower() for note in body["notes"])


def test_enough_jobs_from_skills_have_no_few_jobs_note(client, monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (make_jobs(15), True))
    body = send_resume(client, roles="").json()
    assert len(body["jobs"]) == 15
    assert body["notes"] == []


def test_typed_roles_never_get_the_few_jobs_note(client):
    assert send_resume(client, roles="data analyst").json()["notes"] == []


def test_skill_search_jobs_are_not_filtered_by_title(client, monkeypatch):
    jobs = make_jobs(12)
    for number in range(3):
        other = make_jobs(1)[0]
        other["id"] = "other" + str(number)
        other["company"] = "Other" + str(number)
        other["title"] = "Backend Developer"
        jobs.append(other)
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (jobs, True))
    # no roles typed: all 15 jobs stay, whatever their title is
    assert len(send_resume(client, roles="").json()["jobs"]) == 15
    # a typed role keeps the title filter
    assert len(send_resume(client, roles="data analyst").json()["jobs"]) == 12


def test_skill_search_still_drops_senior_titles_and_duplicates(client, monkeypatch):
    jobs = make_jobs(12)
    senior = make_jobs(1)[0]
    senior["id"] = "senior"
    senior["company"] = "SeniorCo"
    senior["title"] = "Senior Data Analyst"
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (jobs + [senior] + jobs[:3], True))
    ids = [card["id"] for card in send_resume(client, roles="").json()["jobs"]]
    assert "senior" not in ids
    assert len(ids) == len(set(ids)) == 12


def test_every_job_is_returned_not_only_ten(client, monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (make_jobs(25), True))
    body = send_resume(client).json()
    assert len(body["jobs"]) == 25


def test_jobs_come_sorted_by_the_skills_you_have_and_there_is_no_points_column(client, monkeypatch):
    jobs = make_jobs(3)
    jobs[0]["description"] = "We need tableau power bi spark and kafka."
    jobs[1]["description"] = "We need excel pandas tableau and spark."
    jobs[2]["description"] = "We need excel pandas matplotlib and seaborn."
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (jobs, True))
    resume = b"Skills: excel, pandas, matplotlib, seaborn."
    body = send_resume(client, resume=resume).json()
    assert [card["skills_have"] for card in body["jobs"]] == [4, 2, 0]
    assert all("points" not in card for card in body["jobs"])


def test_jobs_with_fewer_than_four_skills_are_hidden(client, monkeypatch):
    jobs = make_jobs(3)
    jobs[0]["description"] = "We need python and sql."
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (jobs, True))
    body = send_resume(client).json()
    assert len(body["jobs"]) == 2
    assert body["jobs_hidden_few_skills"] == 1


def test_resume_skills_endpoint_reads_the_skills_without_fetching_jobs(client, calls):
    reply = client.post("/resume-skills", files={"resume": ("resume.txt", RESUME)})
    assert reply.status_code == 200
    assert "python" in reply.json()["resume_skills"]
    assert calls == []


def test_the_role_suggestion_endpoint_is_gone(client):
    reply = client.post("/suggest-roles", files={"resume": ("resume.txt", RESUME)})
    assert reply.status_code in (404, 405)


def test_analyze_with_no_jobs_is_404(client, monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: ([], True))
    assert send_resume(client).status_code == 404


def test_jobs_are_fetched_once_and_then_saved(client, calls):
    client.get("/jobs", params={"role": "data analyst"})
    reply = client.get("/jobs", params={"role": "data analyst"})
    assert reply.json()["count"] == 6
    assert len(calls) == 1


def test_refresh_fetches_again(client, calls):
    client.get("/jobs", params={"role": "data analyst"})
    client.get("/jobs", params={"role": "data analyst", "refresh": "true"})
    assert len(calls) == 2


def test_history_remembers_the_analysis(client):
    send_resume(client)
    history = client.get("/history").json()
    assert len(history) == 1
    assert history[0]["roles"] == "data analyst"


def test_unfinished_fetch_is_not_saved_and_is_reported(client, monkeypatch, calls):
    def partial_fetch(role, max_pages=None):
        calls.append(role)
        return make_jobs(), False

    monkeypatch.setattr(main, "fetch_jobs", partial_fetch)
    first = client.get("/jobs", params={"role": "data analyst"}).json()
    client.get("/jobs", params={"role": "data analyst"})
    assert first["complete"] is False
    assert len(calls) == 2

    reply = send_resume(client)
    assert reply.status_code == 200
    assert len(reply.json()["notes"]) == 1


def test_unfinished_skill_search_is_not_saved_and_is_reported(client, monkeypatch):
    monkeypatch.setattr(main, "fetch_jobs", lambda role, max_pages=None: (make_jobs(15), False))
    body = send_resume(client, roles="").json()
    assert any("pandas" in note for note in body["notes"])
    assert database.get_saved_jobs(settings.DB_PATH, "skill:pandas") == []


def test_finished_fetch_has_no_notes(client):
    assert send_resume(client).json()["notes"] == []


def test_only_pdf_and_txt_are_accepted(client):
    reply = client.post("/analyze", files={"resume": ("resume.docx", RESUME)}, data={"roles": "data analyst"})
    assert reply.status_code == 400


def test_big_resume_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "MAX_RESUME_BYTES", 10)
    reply = send_resume(client)
    assert reply.status_code == 413


def test_unreadable_pdf_is_a_clean_error(client):
    reply = client.post("/analyze", files={"resume": ("resume.pdf", b"not a pdf")}, data={"roles": "data analyst"})
    assert reply.status_code == 400
