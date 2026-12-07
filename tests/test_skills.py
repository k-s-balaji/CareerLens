import numpy as np

from app import embedder
from app.skill_model import make_phrases, meaning_skills
from app.skills import find_skills


def test_finds_skills_in_text():
    found = find_skills("I use Python, SQL and scikit-learn every day")
    assert "python" in found
    assert "sql" in found
    assert "scikit-learn" in found


def test_java_is_not_found_inside_javascript():
    found = find_skills("only javascript here")
    assert "javascript" in found
    assert "java" not in found


def test_plus_signs_are_kept():
    assert "c++" in find_skills("worked with c++ and linux")


def test_no_skills_in_plain_text():
    assert find_skills("i love cooking pasta") == []


def test_make_phrases_gives_one_two_and_three_word_phrases():
    phrases = make_phrases("deep learning projects")
    assert "deep" in phrases
    assert "deep learning" in phrases
    assert "deep learning projects" in phrases


def test_meaning_skills_catches_matching_phrase():
    assert "deep learning" in meaning_skills("worked on deep learning projects")


def test_meaning_skills_ignores_unrelated_text():
    assert meaning_skills("cooking pasta") == []


def test_r_is_found_in_a_skills_list():
    assert "r programming" in find_skills("skills: python, r, sql")
    assert "r programming" in find_skills("worked with r language and rstudio")


def test_r_is_not_found_in_other_places():
    assert "r programming" not in find_skills("worked in r&d on a r b c")


def test_newer_ai_skills_are_found():
    found = find_skills("prompt engineering, fine-tuning, node.js, c# and xgboost")
    for skill in ["prompt engineering", "fine-tuning", "node.js", "c#", "xgboost"]:
        assert skill in found


def test_make_phrases_follows_the_text_order_and_respects_the_limit():
    text = " ".join("word" + str(i) for i in range(2000))
    phrases = make_phrases(text)
    assert len(phrases) == 3000
    assert phrases[0] == "word0"
    assert "word0 word1 word2" in phrases


def test_meaning_skills_never_turns_javascript_into_java(monkeypatch):
    def same_vector_for_java(texts, batch_size=32):
        rows = []
        for text in texts:
            vector = np.zeros(8)
            vector[0 if text.startswith("java") else 1] = 1
            rows.append(vector)
        return np.array(rows)

    monkeypatch.setattr(embedder, "embed_texts", same_vector_for_java)
    found = meaning_skills("javascript")
    assert "javascript" in found
    assert "java" not in found
