import re
from collections import Counter

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from app.normalize import ABBREVIATIONS

EXTRA_STOP = {
    "experience", "experienced", "strong", "knowledge", "ability", "skills", "skill", "work", "working",
    "team", "teams", "years", "year", "required", "requirements", "requirement", "preferred",
    "responsibilities", "responsibility", "including", "etc", "understanding", "proficiency", "proficient",
    "excellent", "good", "great", "using", "use", "used", "role", "job", "position", "company", "candidate",
    "candidates", "looking", "join", "will", "must", "should", "new", "key", "various", "related",
    "relevant", "plus", "bonus", "ideal", "minimum", "least", "across", "within", "ensure", "help",
    "ability", "familiarity", "hands", "background", "degree", "bachelor", "master", "need", "needs",
    "seeking", "hiring", "opportunity", "apply",
}

STOP = set(ENGLISH_STOP_WORDS) | EXTRA_STOP

BREAKS = re.compile(
    r"[,;:|/\\()\[\]{}\n\r!?\u2022\u00b7]+|\.\s|\s(?:and|or|with|using|including|such as|etc)\s"
)


def phrases_in(text):
    found = set()
    for chunk in BREAKS.split(text.lower()):
        tokens = [token.strip(".-") for token in re.findall(r"[a-z0-9+.\-]+", chunk)]
        tokens = [token for token in tokens if token]
        for size in (1, 2, 3):
            for start in range(len(tokens) - size + 1):
                part = tokens[start:start + size]
                if part[0] in STOP or part[-1] in STOP:
                    continue
                if all(token.isdigit() for token in part):
                    continue
                phrase = " ".join(part)
                if len(phrase) < 3 and phrase not in ABBREVIATIONS:
                    continue
                found.add(phrase)
    return found


def candidates_for(texts, min_docs=2):
    counts = Counter()
    for text in texts:
        counts.update(phrases_in(text))
    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return [phrase for phrase, count in ranked if count >= min_docs]
