import numpy as np
import pandas as pd

from app import database, embedder
from app.analysis import job_vectors_for, run_analysis


def make_rows(count=6):
    rows = []
    for i in range(count):
        rows.append(
            {
                "id": "job" + str(i),
                "title": "Data Analyst",
                "company": "Company" + str(i),
                "description": "We need python sql tableau excel and power bi. 2 years experience.",
                "link": "https://example.com/" + str(i),
            }
        )
    return rows


RESUME = "Skills: python, sql, pandas, excel. Built dashboards."


def test_run_analysis_gives_all_parts():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    for key in ["resume_skills", "jobs_checked", "counts", "jobs", "skill_ideas", "learning_plan"]:
        assert key in result
    assert "python" in result["resume_skills"]
    assert result["jobs_checked"] == 6
    assert sum(result["counts"].values()) == 6


def test_missing_skills_show_up_in_the_plan():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    planned = [step["skill"] for step in result["learning_plan"]]
    assert "tableau" in planned or "power bi" in planned


def test_run_analysis_with_no_jobs_gives_none():
    assert run_analysis(RESUME, [], ["data analyst"]) is None


def test_result_shows_weights_and_why_each_job_matched():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    assert result["score_weights"] == [0.5, 0.2, 0.3]
    cards = result["jobs"]
    assert cards
    assert all("matched_by" in card for card in cards)


def test_cards_show_job_specific_gaps_and_recommendations():
    rows = make_rows()
    for row in rows:
        row["description"] = (
            "<h3>Requirements</h3><p>Python</p><p>SQL</p><p>Tableau</p><p>Excel</p>"
            "<h3>Nice to have</h3><p>Power BI</p>"
        )
    result = run_analysis("Skills: python, sql, excel.", rows, ["data analyst"])
    cards = result["jobs"]
    assert cards
    card = cards[0]
    for key in ["skills_have", "missing_essential", "missing_optional", "missing_unclear", "missing"]:
        assert key in card
    assert card["skills_have"] == 3
    assert card["missing_essential"] == ["tableau"]
    assert card["missing_optional"] == ["power bi"]
    recommendations = result["gap_recommendations"]
    assert recommendations["add"][0]["skill"] == "tableau"
    assert recommendations["add"][0]["essential"] == 6
    assert recommendations["advice"][0].startswith("Add or learn tableau")


def test_cards_have_no_percentages():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    cards = result["jobs"]
    assert cards
    for card in cards:
        assert not {"match", "remaining", "gain"} & set(card)


def test_unknown_tags_do_not_count_as_skills():
    rows = make_rows()
    for row in rows:
        row["tags"] = "Applied-AI-Engineer|Solutions|Python-Developer"
    result = run_analysis(RESUME, rows, ["data analyst"])
    cards = result["jobs"]
    everything = [skill for card in cards for skill in card["missing"]]
    assert "applied ai" not in everything
    assert "solutions" not in everything


def test_job_vectors_are_saved_and_reused(tmp_path, monkeypatch):
    path = str(tmp_path / "test.db")
    jobs = pd.DataFrame({"id": ["a", "b"], "text": ["python sql", "tableau excel"]})
    first = job_vectors_for(jobs, path)
    assert first.shape[0] == 2

    asked = []
    original = embedder.embed_documents

    def counting(texts, batch_size=32):
        asked.append(list(texts))
        return original(texts, batch_size)

    monkeypatch.setattr(embedder, "embed_documents", counting)
    second = job_vectors_for(jobs, path)
    assert asked == []
    assert np.allclose(first, second, atol=1e-6)

    changed = pd.DataFrame({"id": ["a", "b"], "text": ["python sql", "power bi"]})
    job_vectors_for(changed, path)
    assert asked == [["power bi"]]


def test_job_vectors_work_without_a_database():
    jobs = pd.DataFrame({"id": ["a"], "text": ["python sql"]})
    assert job_vectors_for(jobs).shape[0] == 1


def test_all_jobs_are_shown_without_a_limit():
    result = run_analysis(RESUME, make_rows(25), ["data analyst"])
    assert len(result["jobs"]) == 25


def test_cards_have_the_job_id():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    cards = result["jobs"]
    assert all(card["id"].startswith("job") for card in cards)


def make_job(job_id, title, description):
    return {
        "id": job_id,
        "title": title,
        "company": "Company" + job_id,
        "description": description,
        "link": "https://example.com/" + job_id,
    }


def test_jobs_are_sorted_from_the_most_skills_you_have_to_the_least():
    rows = [
        make_job("one", "Data Analyst", "We need tableau power bi spark and kafka."),
        make_job("three", "Data Analyst", "We need excel pandas matplotlib and seaborn."),
        make_job("two", "Data Analyst", "We need excel pandas tableau and spark."),
    ]
    resume = "Skills: excel, pandas, matplotlib, seaborn."
    result = run_analysis(resume, rows, ["data analyst"])
    assert [card["id"] for card in result["jobs"]] == ["three", "two", "one"]
    assert [card["skills_have"] for card in result["jobs"]] == [4, 2, 0]


def test_a_common_skill_counts_like_any_other_skill_in_the_order():
    rows = [
        make_job("special", "Data Analyst", "We need tableau power bi spark and kafka."),
        make_job("common", "Data Analyst", "We need python sql git and docker."),
    ]
    result = run_analysis("Skills: python, sql, tableau.", rows, ["data analyst"])
    assert [card["id"] for card in result["jobs"]] == ["common", "special"]
    assert [card["skills_have"] for card in result["jobs"]] == [2, 1]


def test_same_number_of_skills_is_sorted_by_the_sentence_bert_score():
    rows = [
        make_job("far", "Data Analyst", "tableau excel pandas power bi gardening painting cooking."),
        make_job("near", "Data Analyst", "tableau excel pandas power bi built dashboards."),
    ]
    result = run_analysis("Skills: python, sql, pandas, excel. Built dashboards.", rows, ["data analyst"])
    assert result["jobs"][0]["skills_have"] == result["jobs"][1]["skills_have"]
    assert [card["id"] for card in result["jobs"]] == ["near", "far"]


def test_jobs_with_fewer_than_four_skills_are_hidden():
    rows = make_rows(3) + [make_job("small", "Data Analyst", "We need python and sql.")]
    result = run_analysis(RESUME, rows, ["data analyst"])
    assert "small" not in [card["id"] for card in result["jobs"]]
    assert len(result["jobs"]) == 3
    assert result["jobs_hidden_few_skills"] == 1
    assert result["jobs_checked"] == 4


def test_cards_have_the_columns_of_the_table():
    result = run_analysis(RESUME, make_rows(), ["data analyst"])
    card = result["jobs"][0]
    for key in ["title", "company", "skills_have", "missing", "years", "group", "link"]:
        assert "points" not in card
        assert key in card
    assert card["group"] in ["Apply Now", "Quick Upskill", "Long-Term Target"]


def test_the_group_is_only_a_label_and_does_not_change_the_order():
    rows = [
        make_job("stretch", "Data Analyst", "We need excel pandas tableau and spark. 5 years experience."),
        make_job("almost", "Data Analyst", "We need tableau power bi spark and kafka."),
    ]
    result = run_analysis("Skills: excel, pandas.", rows, ["data analyst"])
    assert [card["id"] for card in result["jobs"]] == ["stretch", "almost"]
    assert result["jobs"][0]["group"] == "Long-Term Target"


def test_without_roles_jobs_are_not_filtered_by_title():
    rows = [make_job("a" + str(i), "Data Analyst", "We need python sql tableau excel.") for i in range(12)]
    rows += [make_job("b" + str(i), "Backend Developer", "We need python sql tableau excel.") for i in range(3)]
    with_title_filter = run_analysis(RESUME, rows, ["data analyst"])
    without = run_analysis(RESUME, rows, [])
    assert len(with_title_filter["jobs"]) == 12
    assert len(without["jobs"]) == 15


def test_without_roles_senior_titles_and_duplicates_are_still_dropped():
    rows = [
        make_job("one", "Backend Developer", "We need python sql tableau excel."),
        make_job("one", "Backend Developer", "We need python sql tableau excel."),
        make_job("two", "Senior Backend Developer", "We need python sql tableau excel."),
        make_job("three", "Backend Developer", "We need python sql tableau excel."),
    ]
    rows[3]["company"] = rows[0]["company"]
    result = run_analysis(RESUME, rows, [])
    assert [card["id"] for card in result["jobs"]] == ["one"]
