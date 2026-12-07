from collections import Counter

from app import settings


def group_of(job_skills, years, my_skills):
    if len(job_skills) < settings.MIN_SKILLS:
        return "Not enough info"
    have = sum(skill in my_skills for skill in job_skills)
    missing = len(job_skills) - have
    if years > settings.MAX_YEARS:
        return "Long-Term Target"
    if have / len(job_skills) >= 0.7:
        return "Apply Now"
    if missing <= 2:
        return "Quick Upskill"
    return "Long-Term Target"


def add_groups(jobs, my_skills):
    jobs = jobs.copy()
    jobs["group"] = [group_of(s, y, my_skills) for s, y in zip(jobs["skills"], jobs["years"])]
    jobs["missing"] = jobs["skills"].apply(lambda skills: [s for s in skills if s not in my_skills])
    return jobs


def count_group(jobs, my_skills, name):
    return sum(group_of(s, y, my_skills) == name for s, y in zip(jobs["skills"], jobs["years"]))


def reach_count(jobs, my_skills):
    return sum(
        group_of(s, y, my_skills) in ("Apply Now", "Quick Upskill")
        for s, y in zip(jobs["skills"], jobs["years"])
    )


def demand_count(jobs):
    return Counter(skill for row in jobs["skills"] for skill in row)


def missing_skills(jobs, my_skills):
    return {skill for row in jobs["skills"] for skill in row if skill not in my_skills}


def skill_ideas(jobs, my_skills, top=10):
    demand = demand_count(jobs)
    now = reach_count(jobs, my_skills)
    ideas = []
    for skill in missing_skills(jobs, my_skills):
        gain = reach_count(jobs, my_skills | {skill}) - now
        ideas.append({"skill": skill, "extra_jobs": gain, "asked_by": demand[skill]})
    ideas.sort(key=lambda idea: (-idea["extra_jobs"], -idea["asked_by"], idea["skill"]))
    return ideas[:top]


def learning_plan(jobs, my_skills, steps=3):
    demand = demand_count(jobs)
    current = set(my_skills)
    plan = []
    for _ in range(steps):
        base = reach_count(jobs, current)
        options = sorted(missing_skills(jobs, current))
        if not options:
            break
        gains = {skill: reach_count(jobs, current | {skill}) - base for skill in options}
        best = max(options, key=lambda skill: (gains[skill], demand[skill]))
        plan.append({"skill": best, "gain": gains[best], "asked_by": demand[best]})
        current.add(best)
    return plan
