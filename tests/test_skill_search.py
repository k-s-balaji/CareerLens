from app import settings
from app.skill_search import skills_to_search


def test_every_skill_is_used_except_the_common_ones():
    text = "pytorch and faiss with python, sql and docker"
    picked = skills_to_search(["python", "sql", "docker", "faiss", "pytorch"], text)
    assert sorted(picked) == ["faiss", "pytorch"]


def test_skills_follow_the_order_of_the_resume():
    text = "I used spacy first, then pytorch, then faiss."
    assert skills_to_search(["faiss", "pytorch", "spacy"], text) == ["spacy", "pytorch", "faiss"]


def test_there_is_no_limit_on_how_many_skills_are_used():
    names = ["skill" + str(number) for number in range(30)]
    text = " ".join(names)
    assert skills_to_search(names, text) == names


def test_common_skills_are_used_when_the_resume_has_nothing_else():
    text = "git then python then sql"
    assert skills_to_search(["python", "sql", "git"], text) == ["git", "python", "sql"]


def test_no_skills_gives_an_empty_list():
    assert skills_to_search([], "nothing here") == []


def test_a_skill_listed_twice_is_used_once():
    assert skills_to_search(["pytorch", "pytorch"], "pytorch") == ["pytorch"]


def test_the_common_list_comes_from_one_place(monkeypatch):
    monkeypatch.setattr(settings, "COMMON_SKILLS", {"pytorch"})
    assert skills_to_search(["pytorch", "faiss"], "pytorch faiss") == ["faiss"]
