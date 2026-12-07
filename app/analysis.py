import numpy as np
import pandas as pd

from app import database, embedder, settings
from app.advice import clean_title
from app.cleaning import build_jobs_table, clean
from app.gaps import advice_lines, job_gap, make_lookup, recommend
from app.normalize import canonical
from app.planner import add_groups, count_group, learning_plan, reach_count, skill_ideas
from app.scoring import order_by_skills_have, score_jobs
from app.skill_finder import extract_skill_details
from app.skill_model import meaning_skills

GROUP_NAMES = ["Apply Now", "Quick Upskill", "Long-Term Target", "Not enough info"]

def recommend_roles(jobs, my_skills, top=8):
    """Recommends job roles based on the user's resume skills and matched jobs, including match %."""
    role_stats = {}
    for _, row in jobs.iterrows():
        title = clean_title(row["title"])
        if not title:
            continue
        job_skills = set(row["skills"])
        if not job_skills:
            continue
        matched = len(job_skills & my_skills)
        missing = len(job_skills - my_skills)
        pct = round((matched / len(job_skills)) * 100)
        entry = role_stats.setdefault(
            title, {"jobs": 0, "matched_sum": 0, "missing_sum": 0, "pct_sum": 0, "apply_now": 0}
        )
        entry["jobs"] += 1
        entry["matched_sum"] += matched
        entry["missing_sum"] += missing
        entry["pct_sum"] += pct
        if row["group"] == "Apply Now":
            entry["apply_now"] += 1

    ranked = []
    for title, st_data in role_stats.items():
        count = st_data["jobs"]
        avg_matched = round(st_data["matched_sum"] / count, 1)
        avg_missing = round(st_data["missing_sum"] / count, 1)
        match_pct = int(round(st_data["pct_sum"] / count))
        ranked.append(
            {
                "role": title,
                "jobs": count,
                "apply_now": st_data["apply_now"],
                "avg_matched": avg_matched,
                "avg_missing": avg_missing,
                "match_pct": match_pct,
            }
        )
    ranked.sort(key=lambda r: (-r["match_pct"], -r["apply_now"], r["avg_missing"], -r["jobs"], r["role"]))
    return ranked[:top]



def find_resume_skills(resume_text):
    return [item["name"] for item in extract_skill_details(clean(resume_text))]


def job_cards(jobs, lookup, my_skills):
    """One card for each job, in the order of the table (the jobs must already be sorted)."""
    cards = []
    for index, row in jobs.iterrows():
        gap = job_gap(row["skills"], my_skills, lookup(index))
        cards.append(
            {
                "id": str(row["id"]),
                "title": clean_title(row["title"]),
                "company": row["company"],
                "skills_have": gap["coverage"],
                "missing_essential": gap["missing_essential"],
                "missing_optional": gap["missing_optional"],
                "missing_unclear": gap["missing_unclear"],
                "missing": list(row["missing"]),
                "years": int(row["years"]),
                "group": row["group"],
                "matched_by": row["matched_by"],
                "link": row["link"],
            }
        )
    return cards


def job_vectors_for(jobs, db_path=None):
    """Meaning vectors for the jobs. With a database path, vectors are saved and reused on the next run."""
    texts = list(jobs["text"])
    if not db_path:
        return embedder.embed_documents(texts)

    ids = [str(job_id) for job_id in jobs["id"]]
    hashes = [embedder.cache_key(text) for text in texts]
    saved = database.get_embeddings(db_path, dict(zip(ids, hashes)))
    missing = [position for position, job_id in enumerate(ids) if job_id not in saved]
    if missing:
        fresh = embedder.embed_documents([texts[position] for position in missing])
        database.save_embeddings(
            db_path, [(ids[position], hashes[position], fresh[n]) for n, position in enumerate(missing)]
        )
        for n, position in enumerate(missing):
            saved[ids[position]] = fresh[n]
    return np.vstack([saved[job_id] for job_id in ids])


def run_analysis(resume_text, job_rows, roles, use_model=False, db_path=None):
    resume_text = clean(resume_text)

    jobs = build_jobs_table(job_rows, roles)
    if jobs.empty:
        return None

    resume_details = extract_skill_details(resume_text)
    resume_skills = [item["name"] for item in resume_details]
    if use_model:
        for skill in meaning_skills(resume_text):
            name = canonical(skill)
            if name not in resume_skills:
                resume_skills.append(name)
    mine = set(resume_skills)

    job_skills = [
        [item["name"] for item in extract_skill_details(text, tags)]
        for text, tags in zip(jobs["text"], jobs["tags"])
    ]
    jobs["skills"] = pd.Series(job_skills, index=jobs.index, dtype=object)

    jobs = score_jobs(jobs, resume_text, mine, job_vectors=job_vectors_for(jobs, db_path))
    jobs = add_groups(jobs, mine)

    near = jobs.sort_values("final", ascending=False).head(settings.NEAR_JOBS)

    lookup = make_lookup(jobs)
    recommendations = recommend(jobs, mine, lookup, near_count=settings.NEAR_JOBS)
    recommendations["advice"] = advice_lines(recommendations)

    plan = learning_plan(near, mine)
    learn_next = [item["skill"] for item in recommendations["add"][: settings.LEARN_TOP]]
    after = mine | set(learn_next)

    # jobs that list fewer skills than MIN_SKILLS are hidden, the rest are sorted by the skills you have
    enough = jobs[jobs["group"] != "Not enough info"]
    ordered = order_by_skills_have(enough, mine)

    return {
        "resume_skills": resume_skills,
        "resume_skill_details": resume_details,
        "jobs_checked": len(jobs),
        "jobs_hidden_few_skills": len(jobs) - len(enough),
        "score_weights": list(settings.WEIGHTS),
        "counts": {name: int((jobs["group"] == name).sum()) for name in GROUP_NAMES},
        "jobs": job_cards(ordered, lookup, mine),
        "gap_recommendations": recommendations,
        "role_recommendations": recommend_roles(enough, mine),
        "skill_ideas": skill_ideas(near, mine, top=20),
        "learning_plan": plan,
        "learn_next": learn_next,
        "reach_now": reach_count(jobs, mine),
        "reach_after": reach_count(jobs, after),
        "good_fit_after": count_group(jobs, after, "Apply Now"),
    }
