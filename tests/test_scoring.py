import pandas as pd

from app.scoring import coverage_score, count_skills_have, final_score, order_by_skills_have, score_jobs, tfidf_scores


def test_same_text_scores_one():
    scores = tfidf_scores("python sql pandas", ["python sql pandas"])
    assert scores[0] > 0.99


def test_different_text_scores_low():
    scores = tfidf_scores("python sql pandas", ["gardening and cooking recipes"])
    assert scores[0] < 0.2


def test_coverage_counts_matching_skills():
    assert coverage_score(["python", "sql", "aws"], {"python", "sql"}) == 2 / 6


def test_final_score_uses_the_weights():
    assert final_score(1, 1, 1) == 1.0
    assert abs(final_score(0, 0, 1) - 0.3) < 1e-9
    assert abs(final_score(1, 0, 0) - 0.5) < 1e-9


def test_score_jobs_adds_the_score_columns():
    jobs = pd.DataFrame(
        {
            "text": ["python sql dashboards", "painting walls and ceilings"],
            "skills": [["python", "sql"], []],
        }
    )
    scored = score_jobs(jobs, "python sql pandas", {"python", "sql"})
    for column in ["tfidf", "semantic", "coverage", "final"]:
        assert column in scored.columns
    assert scored.loc[0, "final"] > scored.loc[1, "final"]


def test_final_score_can_use_other_weights():
    assert abs(final_score(1, 0, 0, weights=(0.2, 0.3, 0.5)) - 0.2) < 1e-9
    assert abs(final_score(0, 0, 1, weights=(0.2, 0.3, 0.5)) - 0.5) < 1e-9


def test_final_score_follows_the_setting(monkeypatch):
    from app import settings

    monkeypatch.setattr(settings, "WEIGHTS", (0.0, 0.0, 1.0))
    assert final_score(1, 1, 0.25) == 0.25


def test_it_counts_the_skills_of_the_job_that_the_resume_has():
    assert count_skills_have(["pytorch", "faiss", "spacy"], {"pytorch", "spacy", "excel"}) == 2
    assert count_skills_have(["pytorch", "faiss"], {"excel"}) == 0
    assert count_skills_have([], {"excel"}) == 0


def test_a_common_skill_counts_like_any_other_skill():
    assert count_skills_have(["python", "sql", "pytorch"], {"python", "sql", "pytorch"}) == 3


def test_zero_missing_comes_before_one_missing_and_two_missing():
    mine = set("abcdefghijkl")
    jobs = pd.DataFrame(
        {
            "id": ["two_missing", "zero_missing", "one_missing"],
            "skills": [
                list("abcdefghij") + ["x", "y"],
                list("abcd"),
                list("abc") + ["x"],
            ],
            "semantic": [0.9, 0.1, 0.5],
        }
    )
    ordered = order_by_skills_have(jobs, mine)
    assert list(ordered["id"]) == ["zero_missing", "one_missing", "two_missing"]
    assert list(ordered["missing_count"]) == [0, 1, 2]


def test_same_missing_count_is_sorted_by_most_skills_have_then_semantic():
    jobs = pd.DataFrame(
        {
            "id": ["low", "tie_near", "high", "tie_far"],
            "skills": [["a", "x"], ["a", "b", "x"], ["a", "b", "c", "x"], ["a", "b", "x"]],
            "semantic": [0.99, 0.8, 0.1, 0.2],
        }
    )
    ordered = order_by_skills_have(jobs, {"a", "b", "c"})
    assert list(ordered["id"]) == ["high", "tie_near", "tie_far", "low"]
    assert list(ordered["missing_count"]) == [1, 1, 1, 1]
    assert list(ordered["have"]) == [3, 2, 2, 1]
