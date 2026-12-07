import logging

import requests
from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from app import database, settings
from app.analysis import find_resume_skills, run_analysis
from app.jobs_api import fetch_jobs
from app.resume_reader import read_resume
from app.skill_search import skills_to_search

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = FastAPI(title="Resume Analyzer")

RESUME_TYPES = (".pdf", ".txt")


def split_roles(text):
    # no roles typed gives an empty list, nothing is added by default
    return [role.strip() for role in (text or "").split(",") if role.strip()]


def jobs_for_role(role, refresh=False):
    """Returns (jobs, complete). Jobs are saved only when every page was loaded."""
    if not refresh:
        saved = database.get_saved_jobs(settings.DB_PATH, role, settings.JOBS_MAX_AGE_HOURS)
        if saved:
            return saved, True
    fresh, complete = fetch_jobs(role, settings.MAX_PAGES)
    if fresh and complete:
        database.save_jobs(settings.DB_PATH, role, fresh)
    return fresh, complete


def jobs_for_skill(skill, refresh=False):
    """Returns (jobs, complete). A short search (a few pages) for one skill.

    It is saved under its own name ("skill:pytorch"), apart from the role searches.
    """
    key = "skill:" + skill
    if not refresh:
        saved = database.get_saved_jobs(settings.DB_PATH, key, settings.JOBS_MAX_AGE_HOURS)
        if saved:
            return saved, True
    fresh, complete = fetch_jobs(skill, settings.SKILL_SEARCH_PAGES)
    if fresh and complete:
        database.save_jobs(settings.DB_PATH, key, fresh)
    return fresh, complete


def load_resume(resume):
    """Checks the file and returns the resume text."""
    name = resume.filename or ""
    if not name.lower().endswith(RESUME_TYPES):
        raise HTTPException(status_code=400, detail="Upload your resume as a PDF or TXT file")
    data = resume.file.read(settings.MAX_RESUME_BYTES + 1)
    if len(data) > settings.MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="The resume is larger than " + str(settings.MAX_RESUME_MB) + " MB")
    try:
        text = read_resume(name, data)
    except Exception:
        log.exception("Could not read the resume")
        raise HTTPException(status_code=400, detail="The resume file could not be read")
    if not text.strip():
        raise HTTPException(status_code=400, detail="The resume has no readable text")
    return text


def collect_jobs(role_list, refresh, notes):
    """Jobs for every typed role. A role typed twice is loaded only once."""
    rows = []
    loaded = set()
    for role in role_list:
        key = role.lower().strip()
        if key in loaded:
            continue
        loaded.add(key)
        jobs, complete = jobs_for_role(role, refresh)
        rows += jobs
        if not complete:
            notes.append(
                "Only part of the jobs for '" + role + "' could be loaded because the job site stopped "
                "answering. The results use what was loaded, and these jobs were not saved."
            )
    return rows


def collect_skill_jobs(skills, refresh, notes):
    """Jobs found by searching with each skill. A skill that fails is skipped, the others go on."""
    rows = []
    failed = []
    partial = []
    for skill in skills:
        try:
            jobs, complete = jobs_for_skill(skill, refresh)
        except requests.RequestException:
            log.warning("Could not search jobs for the skill %r", skill)
            failed.append(skill)
            continue
        rows += jobs
        if not complete:
            partial.append(skill)

    if skills and len(failed) == len(skills):
        raise requests.RequestException("Every skill search failed")
    if failed:
        notes.append(
            "The job search failed for these skills: " + ", ".join(failed) + ". The results use the other skills."
        )
    if partial:
        notes.append(
            "Only part of the jobs could be loaded for these skills because the job site stopped answering: "
            + ", ".join(partial) + ". These searches were not saved."
        )
    return rows


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/jobs")
def list_jobs(role: str, refresh: bool = False, limit: int = 20):
    try:
        jobs, complete = jobs_for_role(role, refresh)
    except requests.RequestException:
        raise HTTPException(status_code=502, detail="Could not reach the job site")
    return {"role": role, "count": len(jobs), "complete": complete, "jobs": jobs[:limit]}


@app.post("/resume-skills")
def read_skills(resume: UploadFile = File(...)):
    """Reads the resume and gives the skills found in it. It does not fetch any jobs."""
    return {"resume_skills": find_resume_skills(load_resume(resume))}


@app.post("/analyze")
def analyze(
    resume: UploadFile = File(...),
    roles: str = Form(""),
    refresh: bool = Form(False),
    use_model: bool = Form(False),
):
    resume_text = load_resume(resume)

    # roles the user typed (can be empty)
    typed = split_roles(roles)

    notes = []
    searched_skills = []
    try:
        if typed:
            rows = collect_jobs(typed, refresh, notes)
        else:
            # the roles box is empty, so search with the skills of the resume
            searched_skills = skills_to_search(find_resume_skills(resume_text), resume_text)
            rows = collect_skill_jobs(searched_skills, refresh, notes)
    except requests.RequestException:
        raise HTTPException(status_code=502, detail="Could not reach the job site")

    if typed:
        none_found = "No jobs found - try different job titles"
    else:
        none_found = "No jobs were found with the skills of your resume. Please type a role you want."

    # with no typed roles, no job is removed because of its title (only senior titles and duplicates are)
    result = run_analysis(resume_text, rows, typed, use_model, settings.DB_PATH)
    if result is None or not result["jobs"]:
        raise HTTPException(status_code=404, detail=none_found)

    if not typed and len(result["jobs"]) < settings.FEW_JOBS:
        notes.append(
            "Searching with your skills found only " + str(len(result["jobs"])) + " jobs. The job site may "
            "search by job title more than by skill. Please type a role in the box 'Roles you want' to find more jobs."
        )

    database.save_analysis(settings.DB_PATH, typed or ["resume skills"], result["resume_skills"], result["counts"])

    return {
        "notes": notes,
        "search_mode": "roles" if typed else "skills",
        "roles": typed,
        "search_skills": searched_skills,
        **result,
    }


@app.get("/history")
def history(limit: int = 20):
    return database.list_analyses(settings.DB_PATH, limit)
