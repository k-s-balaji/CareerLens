from app.phrases import candidates_for, phrases_in


def test_phrases_include_skill_names():
    found = phrases_in("Experience with Python, SQL and machine learning.")
    assert "python" in found
    assert "sql" in found
    assert "machine learning" in found


def test_phrases_do_not_start_or_end_with_filler_words():
    found = phrases_in("strong knowledge of data analysis")
    assert "data analysis" in found
    assert "knowledge" not in found
    assert "of data" not in found


def test_numbers_alone_are_not_phrases():
    assert "2024" not in phrases_in("since 2024 we use python")


def test_candidates_need_to_appear_in_enough_jobs():
    texts = ["we use python and tableau", "python and power bi", "just cooking pasta"]
    assert candidates_for(texts, min_docs=2) == ["python"]
    assert "tableau" in candidates_for(texts, min_docs=1)
