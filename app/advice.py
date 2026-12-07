import re
import unicodedata
from collections import Counter

from app import settings
from app.cleaning import FILLER_WORDS, title_key


def clean_title(title):
    # remove emojis and other symbols
    text = "".join(ch for ch in str(title) if unicodedata.category(ch) not in ("So", "Sk", "Cs", "Cf", "Cn"))
    parts = [part.strip() for part in text.split(",")]
    # drop trailing parts like "Remote- Contract"
    while len(parts) > 1:
        words = re.findall(r"\w+", parts[-1].lower())
        if words and all(word in FILLER_WORDS for word in words):
            parts.pop()
        else:
            break
    return re.sub(r"\s+", " ", ", ".join(parts)).strip()


def experience_driven(job_skills, missing, years):
    # a Stretch job whose skills alone would have been Good fit or Almost there
    if years <= settings.MAX_YEARS or not job_skills:
        return False
    have = len(job_skills) - len(missing)
    return have / len(job_skills) >= 0.7 or len(missing) <= 2


def top_missing_by_group(jobs, group, top=5):
    rows = jobs[jobs["group"] == group]
    counts = Counter()
    for skills, missing, years in zip(rows["skills"], rows["missing"], rows["years"]):
        # jobs held back only by experience say nothing about skills to learn
        if group == "Long-Term Target" and experience_driven(skills, missing, years):
            continue
        for skill in missing:
            counts[skill] += 1
    ranked = sorted(counts, key=lambda skill: (-counts[skill], skill))
    return [{"skill": skill, "jobs": counts[skill]} for skill in ranked[:top]]


def titles_by_group(jobs, group, roles, top=5):
    typed = [role.lower().strip() for role in roles if role.strip()]
    rows = jobs[jobs["group"] == group]
    counts = Counter()
    shown = {}
    for raw in rows["title"]:
        title = clean_title(raw)
        key = title_key(title)
        # skip titles that are just the roles the user typed
        if any(role in key for role in typed):
            continue
        counts[key] += 1
        shown.setdefault(key, title)
    ranked = sorted(counts, key=lambda key: (-counts[key], key))
    return [{"title": shown[key], "jobs": counts[key]} for key in ranked[:top]]
