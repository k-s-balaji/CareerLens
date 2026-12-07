from app import settings
from app.cleaning import build_jobs_table
from app.roles import expand_roles, expand_slashes, explain_match


def make_job(job_id, title, company=None, description=""):
    return {
        "id": job_id,
        "title": title,
        "company": company or "Company" + job_id,
        "description": description,
        "link": "",
        "tags": "",
    }


def test_slash_roles_are_split():
    assert expand_slashes("AI/ML Engineer") == ["ai engineer", "ml engineer"]
    assert expand_slashes("data analyst") == ["data analyst"]


def test_ai_ml_engineer_finds_machine_learning_engineer_titles():
    expanded = expand_roles(["AI/ML Engineer"], use_related=False)
    assert explain_match("Machine Learning Engineer", expanded) != ""
    assert explain_match("AI Engineer", expanded) != ""


def test_related_titles_are_found_only_when_switched_on():
    on = expand_roles(["data analyst"], use_related=True)
    off = expand_roles(["data analyst"], use_related=False)
    assert explain_match("Business Intelligence Analyst", on) != ""
    assert explain_match("Business Intelligence Analyst", off) == ""


def test_unrelated_titles_are_not_added():
    expanded = expand_roles(["data analyst"], use_related=True)
    assert explain_match("Data Engineer", expanded) == ""
    assert explain_match("Head Chef", expanded) == ""


def test_the_reason_says_how_the_job_matched():
    expanded = expand_roles(["data analyst"], use_related=True)
    assert explain_match("Junior Data Analyst", expanded).startswith("searched:")
    assert explain_match("BI Analyst", expanded).startswith("related:")


def test_searched_roles_come_before_related_ones():
    expanded = expand_roles(["data analyst", "python developer"], use_related=True)
    kinds = [item["kind"] for item in expanded]
    assert kinds == sorted(kinds, key=lambda kind: kind != "searched")


def test_table_filters_titles_and_explains_why(monkeypatch):
    monkeypatch.setattr(settings, "USE_RELATED_ROLES", True)
    rows = [make_job(str(i), "Data Analyst") for i in range(12)]
    rows += [make_job("c1", "Head Chef"), make_job("c2", "Waiter")]
    jobs = build_jobs_table(rows, ["data analyst"])
    assert len(jobs) == 12
    assert all(reason.startswith("searched:") for reason in jobs["matched_by"])


def test_table_keeps_jobs_when_too_few_titles_match():
    rows = [make_job("1", "Data Analyst"), make_job("2", "Reporting Specialist"), make_job("3", "Chef")]
    jobs = build_jobs_table(rows, ["data analyst"])
    assert len(jobs) == 3
    reasons = dict(zip(jobs["title"], jobs["matched_by"]))
    assert reasons["Data Analyst"].startswith("searched:")
    assert reasons["Chef"].startswith("kept:")


def test_experience_filters_are_still_applied():
    rows = [
        make_job("1", "Senior Data Analyst"),
        make_job("2", "Data Analyst", description="we need 4 years of experience"),
    ]
    jobs = build_jobs_table(rows, ["data analyst"])
    assert list(jobs["title"]) == ["Data Analyst"]
    assert jobs.loc[0, "years"] == 4


def test_weights_setting_is_checked():
    assert settings.read_weights("0.4,0.2,0.4") == (0.4, 0.2, 0.4)
    assert settings.read_weights("0.5,0.5,0.5") == settings.DEFAULT_WEIGHTS
    assert settings.read_weights("0.5,0.5") == settings.DEFAULT_WEIGHTS
    assert settings.read_weights("a,b,c") == settings.DEFAULT_WEIGHTS
    assert settings.read_weights("-0.5,1,0.5") == settings.DEFAULT_WEIGHTS
