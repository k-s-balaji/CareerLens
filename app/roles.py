import re
from itertools import product

from app import settings

ROLE_GROUPS = [
    [
        "machine learning engineer", "ml engineer", "ai engineer", "artificial intelligence engineer",
        "machine learning developer", "ai developer", "deep learning engineer",
        "applied machine learning engineer",
    ],
    ["data scientist", "applied scientist", "machine learning scientist"],
    [
        "data analyst", "business intelligence analyst", "bi analyst", "reporting analyst",
        "analytics analyst", "bi developer",
    ],
    ["python developer", "python engineer", "python software engineer", "python programmer"],
    ["data engineer", "etl developer", "big data engineer", "analytics engineer"],
    ["software engineer", "software developer"],
    ["backend developer", "backend engineer"],
    ["frontend developer", "frontend engineer", "front end developer", "front end engineer"],
    ["full stack developer", "full stack engineer", "fullstack developer", "fullstack engineer"],
    ["nlp engineer", "natural language processing engineer"],
    ["computer vision engineer", "cv engineer"],
    ["devops engineer", "site reliability engineer", "platform engineer"],
]


def words(text):
    text = text.lower().replace("machine learning", "ml").replace("artificial intelligence", "ai")
    return re.findall(r"[a-z0-9+.\-]+", text)


def word_in_title(word, title_words):
    if len(word) < 4:
        return word in title_words
    return any(t.startswith(word[:6]) for t in title_words)


def phrase_in_title(role_words, title_words):
    def find(i, start):
        if i == len(role_words):
            return True
        end = len(title_words) if i == 0 else start + settings.TITLE_GAP + 1
        for pos in range(start, min(end, len(title_words))):
            if word_in_title(role_words[i], [title_words[pos]]) and find(i + 1, pos + 1):
                return True
        return False

    return find(0, 0)


def normal(text):
    return " ".join(words(text))


def expand_slashes(role):
    parts = []
    for token in role.lower().split():
        options = [option for option in token.split("/") if option]
        parts.append(options or [token])
    results = [" ".join(choice) for choice in product(*parts)]
    return list(dict.fromkeys(results))[:6]


def related_titles(role):
    key = normal(role)
    related = []
    for group in ROLE_GROUPS:
        if key in {normal(item) for item in group}:
            related += [item for item in group if normal(item) != key]
    return list(dict.fromkeys(related))


def expand_roles(roles, use_related=None):
    if use_related is None:
        use_related = settings.USE_RELATED_ROLES

    expanded = []
    seen = set()

    searched = []
    for role in roles:
        for option in expand_slashes(role):
            searched.append((option, role))

    for option, role in searched:
        if normal(option) not in seen:
            seen.add(normal(option))
            expanded.append({"title": option, "kind": "searched", "source": role})

    if use_related:
        for option, role in searched:
            for other in related_titles(option):
                if normal(other) not in seen:
                    seen.add(normal(other))
                    expanded.append({"title": other, "kind": "related", "source": option})

    return expanded


def explain_match(title, expanded):
    title_words = words(title)
    for item in expanded:
        if phrase_in_title(words(item["title"]), title_words):
            if item["kind"] == "searched":
                return "searched: " + item["title"] + " (from " + item["source"] + ")"
            return "related: " + item["title"] + " (related to " + item["source"] + ")"
    return ""
