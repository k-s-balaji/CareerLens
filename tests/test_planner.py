import pandas as pd

from app.planner import add_groups, count_group, group_of, learning_plan, reach_count, skill_ideas

FIVE = ["python", "sql", "aws", "docker", "kafka"]


def make_jobs(count=4):
    return pd.DataFrame({"skills": [FIVE] * count, "years": [0] * count})


def test_job_with_few_skills_has_not_enough_info():
    assert group_of(["python", "sql"], 0, {"python"}) == "Not enough info"


def test_good_fit_when_most_skills_are_known():
    assert group_of(FIVE, 0, {"python", "sql", "aws", "docker"}) == "Apply Now"


def test_almost_there_when_two_skills_are_missing():
    assert group_of(FIVE, 0, {"python", "sql", "aws"}) == "Quick Upskill"


def test_stretch_when_many_skills_are_missing():
    assert group_of(FIVE, 0, {"python"}) == "Long-Term Target"


def test_too_many_years_is_always_a_stretch():
    assert group_of(FIVE, 5, set(FIVE)) == "Long-Term Target"


def test_add_groups_adds_group_and_missing():
    jobs = add_groups(make_jobs(2), {"python", "sql", "aws"})
    assert list(jobs["group"]) == ["Quick Upskill", "Quick Upskill"]
    assert jobs.loc[0, "missing"] == ["docker", "kafka"]


def test_reach_count_grows_after_learning_a_skill():
    jobs = make_jobs()
    mine = {"python", "sql", "git"}
    assert reach_count(jobs, mine) == 0
    assert reach_count(jobs, mine | {"aws"}) == 4


def test_skill_ideas_show_extra_jobs():
    ideas = skill_ideas(make_jobs(), {"python", "sql", "git"})
    assert ideas[0]["extra_jobs"] == 4
    assert ideas[0]["asked_by"] == 4


def test_learning_plan_picks_the_skill_that_opens_most_jobs():
    plan = learning_plan(make_jobs(), {"python", "sql", "git"})
    assert plan[0] == {"skill": "aws", "gain": 4, "asked_by": 4}
    assert len(plan) == 3


def test_count_group_counts_one_group():
    assert count_group(make_jobs(), {"python", "sql", "aws", "docker"}, "Apply Now") == 4
