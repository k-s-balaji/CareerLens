import re
from collections import Counter

from bs4 import BeautifulSoup

from app.skill_finder import KNOWN, extract_skills

OPTIONAL_HEADINGS = [
    "nice to have", "nice-to-have", "preferred", "bonus", "a plus", "good to have", "desirable",
    "optional", "extra credit", "would be a plus",
]
ESSENTIAL_HEADINGS = [
    "requirements", "required", "must have", "must-have", "qualifications", "what you'll need",
    "what you need", "you have", "you bring", "you will have", "skills and experience",
    "skills & experience", "about you", "who you are", "essential", "minimum",
]
OTHER_HEADINGS = [
    "responsibilities", "what you'll do", "what you will do", "about us", "about the role", "the role",
    "benefits", "perks", "we offer", "what we offer", "compensation", "salary", "about the company",
    "who we are", "our mission", "your impact", "day to day", "how to apply",
]

OPTIONAL_INLINE = [
    "nice to have", "nice-to-have", "preferred", "a plus", "bonus", "desirable", "good to have",
    "ideally", "optional", "not required",
]
ESSENTIAL_INLINE = [
    "required", "must have", "must-have", "must ", "strong ", "solid ", "proficient", "proficiency",
    "expertise", "expert in", "hands-on", "at least", "minimum", " years of",
]

BLOCK_TAGS = ["p", "li", "div", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "tr"]
RANK = {"essential": 2, "optional": 1}


def text_lines(description):
    soup = BeautifulSoup(str(description), "html.parser")
    for line_break in soup.find_all("br"):
        line_break.replace_with("\n")
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_after("\n")
    lines = []
    for line in soup.get_text("").lower().split("\n"):
        line = re.sub(r"^[\s\-\*\u2022\u00b7]+", "", line).strip()
        if line:
            lines.append(line)
    return lines


def heading_kind(label):
    for marker in OPTIONAL_HEADINGS:
        if marker in label:
            return "optional"
    for marker in ESSENTIAL_HEADINGS:
        if marker in label:
            return "essential"
    for marker in OTHER_HEADINGS:
        if marker in label:
            return "other"
    return None


def inline_kind(text):
    optional = any(marker in text for marker in OPTIONAL_INLINE)
    essential = any(marker in text.replace("not required", "") for marker in ESSENTIAL_INLINE)
    if optional and not essential:
        return "optional"
    if essential and not optional:
        return "essential"
    return None


def skill_importance(description):
    found = {}

    def record(skill, kind):
        if kind is None:
            return
        if RANK.get(kind, 0) > RANK.get(found.get(skill), 0):
            found[skill] = kind

    def read_content(content, section):
        line_kind = inline_kind(content)
        for segment in re.split(r"[;,]", content):
            skills = extract_skills(segment)
            if not skills:
                continue
            kind = inline_kind(segment) or line_kind or section
            for skill in skills:
                record(skill, kind)

    section = None
    for line in text_lines(description):
        labelled = re.match(r"^([^:]{3,45}):\s*(.*)$", line)
        if labelled:
            kind = heading_kind(labelled.group(1))
            if kind is not None:
                section = None if kind == "other" else kind
                if labelled.group(2):
                    read_content(labelled.group(2), section)
                continue

        if (len(line) <= 80 or ":" in line[:50]) and not extract_skills(line):
            kind = heading_kind(line[:50])
            if kind is not None:
                section = None if kind == "other" else kind
                continue

        read_content(line, section)
    return found


def make_lookup(jobs):
    cache = {}

    def lookup(index):
        if index not in cache:
            cache[index] = skill_importance(jobs.loc[index, "description"])
        return cache[index]

    return lookup


def job_gap(job_skills, my_skills, importance):
    have = [skill for skill in job_skills if skill in my_skills]
    missing = [skill for skill in job_skills if skill not in my_skills]
    total = len(job_skills)
    return {
        "have": have,
        "missing_essential": [s for s in missing if importance.get(s) == "essential"],
        "missing_optional": [s for s in missing if importance.get(s) == "optional"],
        "missing_unclear": [s for s in missing if importance.get(s) not in ("essential", "optional")],
        "coverage": len(have),
    }


def recommend(jobs, my_skills, lookup, near_count=50, min_jobs=3, only_known=True, top=8):
    near = jobs.sort_values("final", ascending=False).head(near_count)
    stats = {}
    have_counts = Counter()

    for index, row in near.iterrows():
        importance = lookup(index)
        for skill in set(row["skills"]):
            if skill in my_skills:
                have_counts[skill] += 1
                continue
            if only_known and skill not in KNOWN:
                continue
            kind = importance.get(skill, "unclear")
            entry = stats.setdefault(skill, {"jobs": 0, "essential": 0, "optional": 0, "unclear": 0})
            entry["jobs"] += 1
            entry[kind] += 1

    add = [{"skill": skill, **entry} for skill, entry in stats.items() if entry["jobs"] >= min_jobs]
    add.sort(key=lambda item: (-item["essential"], -item["jobs"], item["skill"]))

    show_more = [{"skill": skill, "jobs": count} for skill, count in have_counts.most_common(top)]
    return {"based_on": len(near), "add": add[:top], "show_more": show_more}


def advice_lines(recommendations, add_count=5, show_count=3):
    total = str(recommendations["based_on"])
    lines = []
    for item in recommendations["add"][:add_count]:
        text = "Add or learn " + item["skill"] + ": asked by " + str(item["jobs"]) + " of your " + total
        text += " best-matching jobs"
        if item["essential"] or item["optional"]:
            text += " (required in " + str(item["essential"]) + ", optional in " + str(item["optional"]) + ")."
        else:
            text += " (the posts do not say if it is required)."
        lines.append(text)
    for item in recommendations["show_more"][:show_count]:
        lines.append(
            "Show " + item["skill"] + " clearly in your project bullets: it is on your resume and asked by "
            + str(item["jobs"]) + " of your " + total + " best-matching jobs."
        )
    return lines
