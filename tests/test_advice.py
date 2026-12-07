import pandas as pd

from app.advice import clean_title, experience_driven, titles_by_group, top_missing_by_group
from app.analysis import run_analysis

RESUME = "Skills: python, sql, pandas, excel. Built dashboards."


def make_rows(count=6):
    return [
        {
            "id": "job" + str(i),
            "title": "Data Analyst",
            "company": "Company" + str(i),
            "description": "We need python sql tableau excel and power bi. 2 years experience.",
            "link": "https://example.com/" + str(i),
        }
        for i in range(count)
    ]


def make_jobs():
    return pd.DataFrame(
        {
            "title": ["Python Developer", "Data Analyst", "Python Developer", "MLOps Engineer"],
            "group": ["Quick Upskill", "Quick Upskill", "Quick Upskill", "Long-Term Target"],
            "skills": [["a", "b", "c", "d"], ["a", "b", "c", "d"], ["a", "b", "c", "d"], ["a", "b"]],
            "missing": [["d"], ["d", "c"], ["c"], ["a", "b"]],
            "years": [0, 0, 0, 0],
        }
    )


def test_top_missing_by_group_counts_jobs():
    top = top_missing_by_group(make_jobs(), "Quick Upskill")
    assert top[0]["skill"] == "c"
    assert top[0]["jobs"] == 2
    assert [item["skill"] for item in top] == ["c", "d"]


def test_titles_by_group_skips_typed_roles():
    titles = titles_by_group(make_jobs(), "Quick Upskill", ["data analyst"])
    assert titles == [{"title": "Python Developer", "jobs": 2}]
    stretch = titles_by_group(make_jobs(), "Long-Term Target", ["data analyst"])
    assert stretch == [{"title": "MLOps Engineer", "jobs": 1}]


def test_run_analysis_has_one_list_of_jobs_and_no_group_sections():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    assert "group_advice" not in result
    assert "groups" not in result
    assert result["jobs"]
    for card in result["jobs"]:
        assert "match" not in card and "remaining" not in card and "gain" not in card
        assert "skills_have" in card


def test_clean_title_removes_emoji_and_filler():
    assert clean_title("\U0001F30D Junior Machine Learning Engineer, Remote- Contract") == "Junior Machine Learning Engineer"
    assert clean_title("AI Trainer (ML Engineering), Remote - Contract") == "AI Trainer (ML Engineering)"
    assert clean_title("Backend Engineer (Ruby), AI Catalog") == "Backend Engineer (Ruby), AI Catalog"


def test_experience_driven_only_when_years_are_the_reason():
    skills = ["a", "b", "c", "d", "e"]
    assert experience_driven(skills, ["e"], 5) is True
    assert experience_driven(skills, ["e"], 2) is False
    assert experience_driven(skills, ["c", "d", "e"], 5) is False


def test_stretch_skills_ignore_jobs_held_back_by_experience():
    jobs = pd.DataFrame(
        {
            "title": ["X", "Y"],
            "group": ["Long-Term Target", "Long-Term Target"],
            "skills": [["a", "b", "c", "d", "e"], ["a", "b", "c", "d", "e"]],
            "missing": [["e"], ["a", "b", "c"]],
            "years": [5, 5],
        }
    )
    top = top_missing_by_group(jobs, "Long-Term Target")
    assert [item["skill"] for item in top] == ["a", "b", "c"]
