import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import numpy as np


def now_text():
    return datetime.now(timezone.utc).isoformat()


def role_key(role):
    return role.strip().lower()


def open_database(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS jobs ("
        "role TEXT, job_id TEXT, title TEXT, company TEXT, description TEXT, "
        "link TEXT, saved_at TEXT, PRIMARY KEY (role, job_id))"
    )
    saved_columns = [row["name"] for row in conn.execute("PRAGMA table_info(jobs)")]
    if "tags" not in saved_columns:
        conn.execute("ALTER TABLE jobs ADD COLUMN tags TEXT")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS analyses ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, roles TEXT, "
        "resume_skills TEXT, jobs_checked INTEGER, good_fit INTEGER, "
        "almost_there INTEGER, stretch INTEGER)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS embeddings ("
        "job_id TEXT PRIMARY KEY, text_hash TEXT, vector BLOB)"
    )
    conn.commit()
    return conn


def save_jobs(path, role, jobs):
    key = role_key(role)
    saved_at = now_text()
    rows = [
        (key, job["id"], job["title"], job["company"], job["description"], job["link"],
         saved_at, job.get("tags", ""))
        for job in jobs
    ]
    with closing(open_database(path)) as conn:
        with conn:
            conn.execute("DELETE FROM jobs WHERE role = ?", (key,))
            conn.executemany(
                "INSERT OR REPLACE INTO jobs "
                "(role, job_id, title, company, description, link, saved_at, tags) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )


def get_saved_jobs(path, role, max_age_hours=24):
    with closing(open_database(path)) as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE role = ?", (role_key(role),)).fetchall()
    if not rows:
        return []

    saved_at = datetime.fromisoformat(rows[0]["saved_at"])
    if datetime.now(timezone.utc) - saved_at > timedelta(hours=max_age_hours):
        return []

    return [
        {
            "id": row["job_id"],
            "title": row["title"],
            "company": row["company"],
            "description": row["description"],
            "link": row["link"],
            "tags": row["tags"] or "",
        }
        for row in rows
    ]

def get_all_jobs(path):
    """Every saved job from every search, with no age limit. A job saved under two searches is returned once."""
    with closing(open_database(path)) as conn:
        rows = conn.execute("SELECT * FROM jobs").fetchall()

    jobs = {}
    for row in rows:
        if row["job_id"] in jobs:
            continue
        jobs[row["job_id"]] = {
            "id": row["job_id"],
            "title": row["title"],
            "company": row["company"],
            "description": row["description"],
            "link": row["link"],
            "tags": row["tags"] or "",
        }
    return list(jobs.values())

def save_analysis(path, roles, resume_skills, counts):
    with closing(open_database(path)) as conn:
        with conn:
            conn.execute(
                "INSERT INTO analyses (created_at, roles, resume_skills, jobs_checked, "
                "good_fit, almost_there, stretch) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    now_text(),
                    ", ".join(roles),
                    ", ".join(resume_skills),
                    sum(counts.values()),
                    counts.get("Apply Now", 0),
                    counts.get("Quick Upskill", 0),
                    counts.get("Long-Term Target", 0),
                ),
            )


def list_analyses(path, limit=20):
    with closing(open_database(path)) as conn:
        rows = conn.execute(
            "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def get_embeddings(path, wanted):
    """wanted maps job_id to the hash of its text. Returns only the vectors saved for that same text."""
    with closing(open_database(path)) as conn:
        rows = conn.execute("SELECT job_id, text_hash, vector FROM embeddings").fetchall()
    return {
        row["job_id"]: np.frombuffer(row["vector"], dtype=np.float32)
        for row in rows
        if wanted.get(row["job_id"]) == row["text_hash"]
    }


def save_embeddings(path, items):
    """items is a list of (job_id, text_hash, vector)."""
    rows = [(job_id, text_hash, np.asarray(vector, dtype=np.float32).tobytes()) for job_id, text_hash, vector in items]
    with closing(open_database(path)) as conn:
        with conn:
            conn.executemany(
                "INSERT OR REPLACE INTO embeddings (job_id, text_hash, vector) VALUES (?, ?, ?)", rows
            )
