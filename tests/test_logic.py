"""Pure logic: skills, cleaning, roles, scoring, grouping, gaps, table helpers, evaluation."""
import pandas as pd

from app import evaluation, gaps, planner, roles, scoring, settings, table
from app.advice import clean_title, top_missing_by_group
from app.cleaning import build_jobs_table, clean, years_needed
from app.normalize import canonical
from app.skill_finder import extract_skill_details
from app.skills import find_skills


def job_rows(specs):
    return [{"id": i, "title": t, "company": c, "description": "python sql", "link": "", "tags": ""}
            for i, t, c in specs]


def test_skill_detection():
    assert find_skills("javascript developer") == ["javascript"]  # java is not inside javascript
    assert set(find_skills("Python, C++ and Node.js")) == {"python", "c++", "node.js"}
    assert "r programming" in find_skills("Skills: Python, R, SQL")
    assert "r programming" not in find_skills("worked in R&D and a/r team")
    assert canonical("ML") == "machine learning" and canonical("sklearn") == "scikit-learn"
    found = extract_skill_details("we use python and k8s", tags="Machine-Learning|Applied AI|Remote")
    assert {s["name"] for s in found} == {"python", "kubernetes", "machine learning"}  # job-type tags ignored


def test_jobs_table_cleaning_and_years_asked():
    rows = job_rows([("1", "Data Analyst", "A"), ("1", "Data Analyst", "A"), ("2", "Data Analyst", "A"),
                     ("3", "Senior Data Analyst", "B"), ("4", "Chef", "C")])
    few = build_jobs_table(rows, ["data analyst"])
    assert list(few["id"]) == ["1", "4"]  # duplicate id, same company+title, senior all dropped
    assert "too few title matches" in few.loc[few["id"] == "4", "matched_by"].iloc[0]  # fallback keeps Chef
    many = job_rows([(str(n), "Data Analyst", f"Co{n}") for n in range(12)] + [("x", "Chef", "Z")])
    assert "x" not in set(build_jobs_table(many, ["data analyst"])["id"])  # enough matches, so strict
    assert build_jobs_table([], ["data analyst"]).empty
    assert clean("<p>Hello&nbsp;<b>World</b></p>") == "hello world"
    assert years_needed("5+ years of python") == 5 and years_needed("3-5 years of sql") == 3
    assert years_needed("Founded 10 years ago. We need 2 years of sql.") == 2  # company age is not experience
    assert years_needed("20 years of sql") == 0 and years_needed("no experience needed") == 0


def test_role_expansion_and_matching():
    titles = {r["title"]: r["kind"] for r in roles.expand_roles(["ml/ai engineer"], use_related=False)}
    assert titles == {"ml engineer": "searched", "ai engineer": "searched"}
    related = roles.expand_roles(["data analyst"], use_related=True)
    assert any(r["kind"] == "related" for r in related)
    searched = roles.expand_roles(["ml engineer"], use_related=False)
    assert roles.explain_match("Machine Learning Engineer", searched).startswith("searched")
    assert roles.explain_match("Pastry Chef", searched) == ""


def test_scoring_weights_and_ranking():
    assert scoring.coverage_score(["a", "b"], ["a"]) == 1 / 5
    weights = (0.5, 0.2, 0.3)  # semantic, tfidf, coverage
    assert [scoring.final_score(*v, weights) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))] == [0.5, 0.2, 0.3]
    assert settings.read_weights("0.6,0.2,0.2") == (0.6, 0.2, 0.2)
    assert settings.read_weights("0.9,0.9,0.9") == settings.DEFAULT_WEIGHTS  # must sum to 1
    assert settings.read_weights("abc") == settings.DEFAULT_WEIGHTS
    jobs = pd.DataFrame({"text": ["python pandas machine learning", "cooking baking kitchen"],
                         "skills": [["python", "pandas"], ["cooking"]]})
    scored = scoring.score_jobs(jobs, "python pandas machine learning model", {"python", "pandas"})
    assert scored["final"].iloc[0] > scored["final"].iloc[1]
    assert list(scoring.order_by_skills_have(scored, {"python"})["skills"].iloc[0]) == ["python", "pandas"]


def test_job_groups_and_learning_plan():
    four = ["a", "b", "c", "d"]
    assert planner.group_of(["a", "b", "c"], 0, set()) == "Not enough info"
    assert planner.group_of(four, 0, {"a", "b", "c"}) == "Apply Now"
    assert planner.group_of(four, 0, {"a", "b"}) == "Quick Upskill"
    assert planner.group_of(four, 0, set()) == "Long-Term Target"
    assert planner.group_of(four, 5, set(four)) == "Long-Term Target"  # too many years asked
    jobs = pd.DataFrame({"skills": [list("abcdef"), list("abcdgh")], "years": [0, 0]})
    plan = planner.learning_plan(jobs, {"a", "b", "c"})
    assert plan[0] == {"skill": "d", "gain": 2, "asked_by": 2}  # d moves both jobs to Quick Upskill
    assert planner.skill_ideas(jobs, {"a", "b", "c"})[0]["skill"] == "d"


def test_requirement_sections_and_gap_advice():
    html = ("<p>Requirements:</p><ul><li>Python, SQL</li></ul><p>Nice to have:</p><ul><li>Docker</li></ul>"
            "<p>About us: we love kubernetes</p>")
    importance = gaps.skill_importance(html)
    assert importance == {"python": "essential", "sql": "essential", "docker": "optional"}
    gap = gaps.job_gap(["python", "sql", "docker", "aws"], {"python"}, importance)
    assert (gap["missing_essential"], gap["missing_optional"], gap["missing_unclear"]) == (["sql"], ["docker"], ["aws"])
    jobs = pd.DataFrame({"final": [4, 3, 2, 1], "skills": [["python", "docker", "aws"]] * 3 + [["python", "aws"]]})
    rec = gaps.recommend(jobs, {"python"}, lambda i: {"docker": "essential"})
    assert [a["skill"] for a in rec["add"]] == ["docker", "aws"]  # required beats more popular
    lines = gaps.advice_lines(rec)
    assert "Add or learn docker: asked by 3 of your 4" in lines[0] and "required in 3" in lines[0]
    assert lines[-1].startswith("Show python clearly")


def test_title_cleanup_and_experience_driven_gaps():
    assert clean_title("Data Analyst, Remote- Contract 🚀") == "Data Analyst"
    jobs = pd.DataFrame({
        "group": ["Long-Term Target"] * 2,
        "skills": [list("abcde"), list("abcde")],
        "missing": [["exp_only"], ["x", "y", "z"]],
        "years": [5, 0],
    })
    # job 1 is held back by 5 years of experience, not by skills, so it says nothing about what to learn
    assert [m["skill"] for m in top_missing_by_group(jobs, "Long-Term Target")] == ["x", "y", "z"]


def test_table_filters_and_screen_rows():
    cards = [{"years": y, "title": "T", "company": "C", "skills_have": 1, "link": "", "missing": ["sql", "docker"],
              "missing_essential": ["sql"], "group": "Apply Now"} for y in (0, 2, 5)]
    assert [len(table.filter_by_experience(cards, f)) for f in table.EXPERIENCE_CHOICES] == [3, 1, 1, 1]
    shown, found, hidden = table.pick_jobs(cards, hide_long=True, show_count="1")
    assert (len(shown), found, hidden) == (1, 2, 1)  # the 5-year job is hidden, then the table is cut to 1
    row = table.screen_rows(cards)[0]
    assert row["Missing Skills"] == "❗sql, docker" and row["Group"] == "🟢 Apply Now"
    assert [table.role_dot(p) for p in (70, 40, 39)] == ["🟢", "🟠", "🔴"]


def test_ranking_metrics_and_weight_tuning():
    assert evaluation.precision_at_k([2, 0, 1, 0, 0]) == 0.4
    assert evaluation.recall_at_k([1, 0, 1], k=3) == 1.0 and evaluation.recall_at_k([0, 0]) is None
    assert evaluation.ndcg_at_k([2, 1, 0]) == 1.0 and evaluation.ndcg_at_k([0, 1, 2]) < 1.0
    # job 1 is the relevant one and only the third score (coverage) points to it
    item = {"components": [[0.9, 0.1, 0.1], [0.1, 0.1, 0.9]], "relevance": [0, 2]}
    data = {"r1": item, "r2": item}
    best = evaluation.select_weights(data)
    assert best[2] > best[0] and abs(sum(best) - 1) < 1e-9
    report = evaluation.compare(data)
    assert report["mode"] == "leave-one-resume-out" and report["warnings"]  # warns: fewer than 5 resumes
    text = evaluation.format_report(report)
    assert "Precision@5" in text and "coverage only" in text
