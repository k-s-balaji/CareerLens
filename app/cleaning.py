import re

import pandas as pd
from bs4 import BeautifulSoup

from app.roles import expand_roles, explain_match

FILLER_WORDS = {
    "remote", "contract", "hybrid", "fulltime", "parttime", "full", "time", "part",
    "worldwide", "global", "freelance",
}
SENIOR_WORDS = r"\b(?:senior|sr|staff|lead|principal|head|director|manager|vp)\b"
COLUMNS = ["id", "title", "company", "description", "link", "tags"]


def clean(text):
    plain = BeautifulSoup(str(text), "html.parser").get_text(" ")
    return re.sub(r"\s+", " ", plain.lower()).strip()


def title_matches(title, roles):
    return explain_match(title, expand_roles(roles)) != ""


def title_key(title):
    tokens = re.findall(r"\w+", str(title).lower())
    kept = [token for token in tokens if token not in FILLER_WORDS]
    return " ".join(kept or tokens)


YEARS = re.compile(r"(\d+)\s*\+?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)\b")
# "founded 10 years ago" or "in business for 20 years" is about the company, not the candidate
NOT_EXPERIENCE_BEFORE = re.compile(r"\b(?:founded|established|in business|been around|history|past|last)\b[^.]{0,30}$")
NOT_EXPERIENCE_AFTER = re.compile(r"^[\s-]*(?:ago|old|in business)\b")


def years_needed(text):
    numbers = []
    for match in YEARS.finditer(text):
        before = text[max(0, match.start() - 40):match.start()]
        after = text[match.end():match.end() + 15]
        if NOT_EXPERIENCE_BEFORE.search(before) or NOT_EXPERIENCE_AFTER.match(after):
            continue
        number = int(match.group(1))
        if number <= 15:
            numbers.append(number)
    return max(numbers) if numbers else 0


def build_jobs_table(job_rows, roles, strict_titles=True, drop_seniors=True):
    jobs = pd.DataFrame(job_rows, columns=COLUMNS)
    if jobs.empty:
        jobs["text"] = []
        jobs["matched_by"] = []
        jobs["years"] = []
        return jobs

    jobs = jobs.drop_duplicates(subset="id").dropna(subset=["title"])
    same_job = jobs["company"].fillna("").str.lower().str.strip() + "|" + jobs["title"].apply(title_key)
    jobs = jobs[~same_job.duplicated()].reset_index(drop=True)
    jobs["description"] = jobs["description"].fillna("")
    jobs["tags"] = jobs["tags"].fillna("")
    jobs["text"] = (jobs["title"] + " " + jobs["description"]).apply(clean)

    if drop_seniors:
        is_senior = jobs["title"].str.lower().str.contains(SENIOR_WORDS, regex=True)
        jobs = jobs[~is_senior].reset_index(drop=True)

    expanded = expand_roles(roles)
    jobs["matched_by"] = jobs["title"].apply(lambda title: explain_match(title, expanded))

    if strict_titles:
        matches = jobs["matched_by"] != ""
        if matches.sum() >= 10:
            jobs = jobs[matches].reset_index(drop=True)
        else:
            jobs.loc[~matches, "matched_by"] = "kept: too few title matches to filter"

    jobs["years"] = jobs["text"].apply(years_needed)
    return jobs
