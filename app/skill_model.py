import re

from app import embedder
from app.phrases import STOP
from app.skills import SKILLS

SKILL_SET = set(SKILLS)


def make_phrases(text, longest=3, limit=3000):
    """One, two and three word phrases in the order they appear, without phrases that start or end with a filler word."""
    tokens = re.findall(r"[a-z0-9+#]+", text.lower())
    phrases = []
    seen = set()
    for start in range(len(tokens)):
        for size in range(1, longest + 1):
            part = tokens[start:start + size]
            if len(part) < size or part[0] in STOP or part[-1] in STOP:
                continue
            phrase = " ".join(part)
            if phrase not in seen:
                seen.add(phrase)
                phrases.append(phrase)
    return phrases[:limit]


def meaning_skills(text, threshold=0.8):
    phrases = make_phrases(text)
    if not phrases:
        return []
    phrase_vectors = embedder.embed_texts(phrases)
    skill_vectors = embedder.embed_texts(SKILLS)
    scores = skill_vectors @ phrase_vectors.T
    best_score = scores.max(axis=1)
    best_phrase = scores.argmax(axis=1)

    found = []
    for skill, score, position in zip(SKILLS, best_score, best_phrase):
        if score < threshold:
            continue
        # The closest phrase may be a different skill that just looks similar (java and javascript).
        # Exact skills are already found by the plain finder, so the model only adds spelling variants.
        closest = phrases[position]
        if closest in SKILL_SET and closest != skill:
            continue
        found.append(skill)
    return found
