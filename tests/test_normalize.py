from app.normalize import canonical


def test_short_forms_become_full_names():
    assert canonical("ML") == "machine learning"
    assert canonical("NLP") == "natural language processing"


def test_pytorch_stays_pytorch():
    assert canonical("PyTorch") == "pytorch"


def test_spelling_variants_join_the_known_skill():
    assert canonical("Scikit Learn") == "scikit-learn"
    assert canonical("sklearn") == "scikit-learn"
    assert canonical("Power-BI") == "power bi"
    assert canonical("Tensor Flow") == "tensorflow"
    assert canonical("ml ops") == "mlops"
    assert canonical("postgres") == "postgresql"
    assert canonical("k8s") == "kubernetes"


def test_label_with_a_bracket_loses_the_bracket():
    assert canonical("Python (computer programming)") == "python"


def test_different_skills_are_not_merged():
    assert canonical("java") == "java"
    assert canonical("javascript") == "javascript"
    assert canonical("java") != canonical("javascript")
    assert canonical("sql") != canonical("nosql")


def test_unknown_skill_is_only_cleaned():
    assert canonical("Stakeholder  Management") == "stakeholder management"


def test_ai_is_left_alone_because_it_is_not_a_skill_on_its_own():
    assert canonical("AI") == "ai"


def test_new_skill_names_keep_their_symbols():
    assert canonical("C#") == "c#"
    assert canonical("Node JS") == "node.js"
    assert canonical("Fine Tuning") == "fine-tuning"
