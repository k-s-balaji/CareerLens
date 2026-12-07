import re

from app.normalize import canonical
from app.phrases import phrases_in
from app.skills import SKILLS, find_skills

KNOWN = set(SKILLS)

ROLE_WORDS = {
    "engineer", "engineers", "developer", "developers", "manager",
    "analyst", "designer", "specialist", "scientist", "architect", "lead", "director", "administrator",
    "consultant", "representative", "executive", "assistant", "coordinator", "officer", "recruiter",
    "writer", "marketer", "senior", "junior",
}

NOISE = {
    "backend", "frontend", "full stack", "fullstack", "software", "data", "remote", "technology",
    "tech", "it", "general", "other", "sales", "marketing", "operations", "support", "product",
    "design", "management", "customer", "finance", "hr", "legal", "business", "web",
    "software development", "web development", "mobile development", "software engineering",
}


def clean_tags(tags):
    if not isinstance(tags, str):
        return []
    cleaned = []
    for tag in tags.split("|"):
        words = [word for word in re.split(r"[\s_\-]+", tag.lower()) if word and word not in ROLE_WORDS]
        phrase = " ".join(words)
        if phrase and len(words) <= 3 and phrase not in NOISE:
            cleaned.append((tag.strip(), phrase))
    return cleaned


def extract_skill_details(text, tags=""):
    found = {}

    def add(name, original, source):
        if not name:
            return
        if name not in found:
            found[name] = {"name": name, "found_as": [], "source": source}
        if original not in found[name]["found_as"]:
            found[name]["found_as"].append(original)

    for skill in find_skills(text):
        add(canonical(skill), skill, "list")

    for phrase in sorted(phrases_in(text)):
        name = canonical(phrase)
        if name in KNOWN:
            add(name, phrase, "list")

    # A tag counts only when it is a known skill. Tags such as "applied ai" or "solutions" describe the
    # job, not a skill, and a resume can never match them.
    for original, phrase in clean_tags(tags):
        name = canonical(phrase)
        if name in KNOWN:
            add(name, original, "himalayas")

    return list(found.values())


def extract_skills(text, tags=""):
    return [item["name"] for item in extract_skill_details(text, tags)]
