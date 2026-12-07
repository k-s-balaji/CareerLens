import re

from app.skills import SKILLS

ABBREVIATIONS = {
    "ml": "machine learning",
    "nlp": "natural language processing",
    "genai": "generative ai",
    "gen ai": "generative ai",
    "llms": "llm",
    "k8s": "kubernetes",
    "js": "javascript",
    "ts": "typescript",
    "sklearn": "scikit-learn",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "cicd": "ci/cd",
    "apis": "api",
    "data viz": "data visualization",
    "amazon web services": "aws",
}


def squash(text):
    return re.sub(r"[^a-z0-9+/#]", "", text.lower())


SKILL_BY_SQUASH = {squash(skill): skill for skill in SKILLS}


def clean_label(text):
    text = re.sub(r"\s*\(.*?\)", "", str(text))
    text = re.sub(r"[_\-]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def canonical(text):
    label = clean_label(text)
    label = ABBREVIATIONS.get(label, label)
    return SKILL_BY_SQUASH.get(squash(label), label)
