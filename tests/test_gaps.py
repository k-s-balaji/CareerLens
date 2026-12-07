import pandas as pd

from app.gaps import advice_lines, job_gap, make_lookup, recommend, skill_importance


def test_requirements_and_nice_to_have_sections():
    html = (
        "<h3>Requirements</h3><ul><li>Python</li><li>SQL</li></ul>"
        "<h3>Nice to have</h3><ul><li>Docker</li></ul>"
    )
    found = skill_importance(html)
    assert found["python"] == "essential"
    assert found["sql"] == "essential"
    assert found["docker"] == "optional"


def test_skill_in_responsibilities_has_no_evidence():
    html = "<h3>Responsibilities</h3><ul><li>Build models with PyTorch</li></ul>"
    assert "pytorch" not in skill_importance(html)


def test_marker_next_to_each_skill_is_used():
    found = skill_importance("Python (required), Docker (preferred)")
    assert found["python"] == "essential"
    assert found["docker"] == "optional"


def test_a_plus_is_optional():
    assert skill_importance("AWS experience is a plus")["aws"] == "optional"


def test_years_of_experience_is_essential():
    assert skill_importance("3+ years of experience with Python")["python"] == "essential"


def test_not_required_is_optional():
    assert skill_importance("Docker (not required)")["docker"] == "optional"


def test_mixed_line_without_section_has_no_evidence():
    found = skill_importance("Strong Python, SQL, Docker; AWS a plus")
    assert found["python"] == "essential"
    assert "sql" not in found
    assert "docker" not in found


def test_colon_headings_work_on_one_line():
    found = skill_importance("Requirements: Python, SQL\nNice to have: Docker")
    assert found["python"] == "essential"
    assert found["sql"] == "essential"
    assert found["docker"] == "optional"


def test_line_with_a_skill_is_not_treated_as_a_heading():
    found = skill_importance("Python required\nSQL")
    assert found["python"] == "essential"
    assert "sql" not in found


def test_essential_wins_when_a_skill_appears_twice():
    html = "<h3>Requirements</h3><p>Python</p><h3>Nice to have</h3><p>Python</p>"
    assert skill_importance(html)["python"] == "essential"


def test_paragraph_with_inline_tags_stays_in_one_line():
    found = skill_importance("<p>Experience with <b>Python</b> is a plus</p>")
    assert found["python"] == "optional"


def test_plain_text_description_without_html():
    found = skill_importance("Requirements\n- Python\n- SQL\nNice to have\n- Docker")
    assert found["python"] == "essential"
    assert found["docker"] == "optional"


def test_job_gap_splits_missing_skills_by_evidence():
    importance = {"aws": "essential", "docker": "optional"}
    gap = job_gap(["python", "aws", "docker", "kafka"], {"python"}, importance)
    assert gap["coverage"] == 1
    assert gap["have"] == ["python"]
    assert gap["missing_essential"] == ["aws"]
    assert gap["missing_optional"] == ["docker"]
    assert gap["missing_unclear"] == ["kafka"]


def test_job_gap_without_skills():
    assert job_gap([], set(), {})["coverage"] == 0


def make_jobs():
    rows = []
    for i in range(6):
        rows.append(
            {
                "final": 0.9 - i * 0.01,
                "skills": ["python", "aws", "docker", "typescript"],
                "description": "<h3>Requirements</h3><p>Python</p><p>AWS</p><h3>Nice to have</h3><p>Docker</p>",
            }
        )
    for i in range(6):
        rows.append(
            {
                "final": 0.1 - i * 0.01,
                "skills": ["typescript", "javascript", "react"],
                "description": "Requirements\nTypeScript\nJavaScript",
            }
        )
    return pd.DataFrame(rows)


def test_recommendations_use_only_the_best_matching_jobs():
    jobs = make_jobs()
    recommendations = recommend(jobs, {"python"}, make_lookup(jobs), near_count=6)
    skills = [item["skill"] for item in recommendations["add"]]
    assert recommendations["based_on"] == 6
    assert "aws" in skills
    assert "docker" in skills
    assert skills.index("aws") < skills.index("docker")
    assert "javascript" not in skills


def test_recommendation_counts_and_evidence():
    jobs = make_jobs()
    recommendations = recommend(jobs, {"python"}, make_lookup(jobs), near_count=6)
    aws = [item for item in recommendations["add"] if item["skill"] == "aws"][0]
    docker = [item for item in recommendations["add"] if item["skill"] == "docker"][0]
    assert aws["jobs"] == 6 and aws["essential"] == 6
    assert docker["optional"] == 6
    assert recommendations["show_more"][0] == {"skill": "python", "jobs": 6}


def test_rare_skills_are_not_recommended():
    jobs = make_jobs()
    jobs.at[0, "skills"] = ["python", "aws", "docker", "typescript", "kafka"]
    recommendations = recommend(jobs, {"python"}, make_lookup(jobs), near_count=6, min_jobs=3)
    assert "kafka" not in [item["skill"] for item in recommendations["add"]]


def test_skills_outside_the_technical_list_are_not_recommended():
    jobs = make_jobs()
    for index in range(6):
        jobs.at[index, "skills"] = ["python", "aws", "communication"]
    recommendations = recommend(jobs, {"python"}, make_lookup(jobs), near_count=6)
    assert "communication" not in [item["skill"] for item in recommendations["add"]]
    open_list = recommend(jobs, {"python"}, make_lookup(jobs), near_count=6, only_known=False)
    assert "communication" in [item["skill"] for item in open_list["add"]]


def test_skills_you_already_have_are_never_recommended():
    jobs = make_jobs()
    recommendations = recommend(jobs, {"python", "aws"}, make_lookup(jobs), near_count=6)
    assert "aws" not in [item["skill"] for item in recommendations["add"]]


def test_advice_lines_are_readable():
    jobs = make_jobs()
    recommendations = recommend(jobs, {"python"}, make_lookup(jobs), near_count=6)
    lines = advice_lines(recommendations)
    assert lines[0].startswith("Add or learn aws: asked by 6 of your 6 best-matching jobs (required in 6")
    assert any(line.startswith("Show python clearly") for line in lines)
