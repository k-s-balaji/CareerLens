import ast
from pathlib import Path

SOURCE = (Path(__file__).resolve().parent.parent / "streamlit_app.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def calls_named(name):
    found = []
    for node in ast.walk(TREE):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == name:
            found.append(node)
    return found


def text_of(node):
    return ast.unparse(node)


def test_results_are_in_one_set_of_three_tabs_and_there_is_no_skills_box():
    tabs = calls_named("tabs")
    assert len(tabs) == 1
    assert len(tabs[0].args[0].elts) == 3
    assert calls_named("multiselect") == []
    assert calls_named("data_editor") == []


def test_removed_visual_elements_are_gone():
    assert "Skills found in your resume" not in SOURCE
    assert "How many jobs to show" not in SOURCE
    assert "Hide jobs asking for more than" not in SOURCE
    assert "Jobs were searched with these skills:" not in SOURCE
    assert "Fetch fresh jobs" not in SOURCE
    assert "Also use Transformers" not in SOURCE
    assert "Past analyses" not in SOURCE
    assert calls_named("checkbox") == []


def test_branding_and_summary_present():
    assert "CareerLens: A resume-based job finder" in SOURCE
    assert "Upload your resume to discover roles ranked by readiness" in SOURCE


def test_the_roles_box_starts_empty():
    boxes = calls_named("text_input")
    assert len(boxes) == 1
    box = boxes[0]
    assert "Target roles" in text_of(box.args[0])
    assert isinstance(box.args[1], ast.Constant) and box.args[1].value == ""


def test_the_screen_has_experience_filter_dropdown():
    boxes = calls_named("selectbox")
    assert len(boxes) == 1
    assert "EXPERIENCE_CHOICES" in text_of(boxes[0])


def test_there_is_one_table_for_the_jobs():
    tables = [call for call in calls_named("dataframe") if "screen_rows" in text_of(call)]
    assert len(tables) == 1
    assert "SCREEN_COLUMNS" in text_of(tables[0])
    # the plain table_rows is used only for the CSV download
    assert SOURCE.count("table_rows(") == 1
    assert "TABLE_COLUMNS" in SOURCE


def test_the_jobs_can_be_downloaded_as_csv():
    buttons = calls_named("download_button")
    assert len(buttons) == 1
    assert "text/csv" in text_of(buttons[0])


def test_the_analysis_shows_progress_steps():
    assert len(calls_named("status")) == 1


def test_the_screen_shows_how_many_jobs_are_shown_out_of_how_many_were_found():
    assert "jobs found" in SOURCE


def test_the_insights_sections_are_kept():
    assert "Roles Based on Your Resume" in SOURCE
    assert "Skills to Learn Next" in SOURCE


def test_the_resume_tips_tab_is_removed():
    assert "Resume Tips" not in SOURCE
    assert "Highlight in Your Resume" not in SOURCE


def test_there_is_an_analyze_button():
    buttons = calls_named("form_submit_button")
    assert len(buttons) == 1
    assert text_of(buttons[0].args[0]) == "'Analyze'"
