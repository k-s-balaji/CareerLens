from app.skill_finder import clean_tags, extract_skill_details, extract_skills

def names(details):
    return [item["name"] for item in details]


def test_known_skills_are_found():
    assert "python" in extract_skills("i use python and sql")


def test_short_form_is_normalized_and_original_is_kept():
    details = extract_skill_details("worked on ml and nlp projects")
    by_name = {item["name"]: item for item in details}
    assert "machine learning" in by_name
    assert "ml" in by_name["machine learning"]["found_as"]
    assert "natural language processing" in by_name


def test_short_form_and_full_name_make_one_skill():
    details = extract_skill_details("machine learning (ml) experience")
    assert names(details).count("machine learning") == 1
    found_as = [item for item in details if item["name"] == "machine learning"][0]["found_as"]
    assert "ml" in found_as
    assert "machine learning" in found_as



def test_without_labels_unknown_skills_are_not_invented():
    assert "stakeholder management" not in names(extract_skill_details("strong stakeholder management"))


def test_role_words_are_removed_from_tags():
    cleaned = clean_tags("Python-Developer|Backend-Engineer|Machine-Learning|Remote")
    phrases = [phrase for tag, phrase in cleaned]
    assert "python" in phrases
    assert "machine learning" in phrases
    assert "backend" not in phrases
    assert "remote" not in phrases


def test_tags_add_skills():
    details = extract_skill_details("we are hiring", tags="Python-Developer|Machine-Learning")
    assert "python" in names(details)
    assert "machine learning" in names(details)


def test_known_tag_is_marked_as_himalayas_skill():
    details = extract_skill_details("we are hiring", tags="Prompt-Engineering")
    assert details[0]["name"] == "prompt engineering"
    assert details[0]["source"] == "himalayas"


def test_tags_that_are_not_skills_are_dropped():
    found = extract_skills("we are hiring", tags="Applied-AI-Engineer|AI-ML|Solutions|Python-Developer")
    assert found == ["python"]


def test_artificial_intelligence_is_not_a_skill():
    assert extract_skills("we build ai products and artificial intelligence systems") == []


def test_nlp_and_its_full_name_are_one_skill():
    details = extract_skill_details("nlp and natural language processing projects")
    assert names(details).count("natural language processing") == 1
    assert "nlp" not in names(details)
    found_as = [item for item in details if item["name"] == "natural language processing"][0]["found_as"]
    assert "nlp" in found_as
