import csv

import numpy as np

from app import database, evaluation, settings
from app.evaluation import (
    compare,
    evaluate_ranking,
    format_report,
    load_eval_data,
    load_labels,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    select_weights,
    weight_grid,
)


def test_precision_at_k():
    assert precision_at_k([1, 0, 2, 0, 0], 5) == 0.4
    assert precision_at_k([1, 0, 2, 0, 0], 2) == 0.5
    assert precision_at_k([], 5) == 0.0


def test_recall_at_k():
    assert recall_at_k([1, 0, 2, 0, 0, 1], 5) == 2 / 3
    assert recall_at_k([1, 0, 2, 0, 0], 2) == 0.5
    assert recall_at_k([0, 0, 0], 5) is None


def test_ndcg_is_one_for_the_ideal_order():
    assert abs(ndcg_at_k([2, 1, 0], 5) - 1.0) < 1e-9


def test_ndcg_for_a_known_order():
    value = ndcg_at_k([0, 1, 2], 3)
    assert abs(value - 0.58688) < 1e-4


def test_ndcg_without_relevant_jobs_is_undefined():
    assert ndcg_at_k([0, 0, 0], 5) is None


def test_weight_grid_covers_all_splits_that_add_to_one():
    grid = weight_grid()
    assert len(grid) == 66
    assert all(abs(sum(weights) - 1) < 1e-9 for weights in grid)
    assert (0.5, 0.2, 0.3) in grid


def make_item(relevance, semantic, tfidf, coverage):
    return {
        "relevance": np.array(relevance),
        "components": np.column_stack([semantic, tfidf, coverage]),
    }


def good_semantic_item():
    return make_item(
        [1, 1, 1, 0, 0, 0, 0, 0],
        [0.9, 0.8, 0.7, 0.3, 0.2, 0.1, 0.15, 0.05],
        [0.1, 0.2, 0.1, 0.9, 0.8, 0.7, 0.6, 0.5],
        [0.3, 0.1, 0.2, 0.4, 0.3, 0.2, 0.1, 0.5],
    )


def good_coverage_item():
    return make_item(
        [1, 1, 0, 0, 0, 0, 0, 0],
        [0.1, 0.5, 0.9, 0.8, 0.7, 0.6, 0.2, 0.3],
        [0.5, 0.1, 0.9, 0.2, 0.3, 0.7, 0.6, 0.4],
        [0.9, 0.8, 0.1, 0.2, 0.15, 0.05, 0.3, 0.25],
    )


def test_ranking_follows_the_weights():
    item = good_semantic_item()
    semantic_rows = evaluate_ranking({"a": item}, (1, 0, 0))
    tfidf_rows = evaluate_ranking({"a": item}, (0, 1, 0))
    assert semantic_rows["a"]["ndcg"] == 1.0
    assert tfidf_rows["a"]["ndcg"] < 1.0


def test_select_weights_finds_the_helpful_component():
    data = {"a": good_semantic_item()}
    chosen = select_weights(data)
    assert evaluate_ranking(data, chosen)["a"]["ndcg"] == 1.0


def test_select_weights_keeps_the_baseline_when_everything_ties():
    same = make_item([1, 0, 0, 1, 0], [0.9, 0.1, 0.2, 0.8, 0.3], [0.9, 0.1, 0.2, 0.8, 0.3], [0.9, 0.1, 0.2, 0.8, 0.3])
    assert select_weights({"a": same}) == settings.DEFAULT_WEIGHTS


def three_resumes():
    return {"a": good_semantic_item(), "b": good_coverage_item(), "c": good_semantic_item()}


def test_held_out_resume_is_never_used_for_tuning(monkeypatch):
    seen = []
    real = evaluation.select_weights

    def spy(train_data, baseline=None, k=5):
        seen.append(set(train_data))
        return real(train_data, baseline, k)

    monkeypatch.setattr(evaluation, "select_weights", spy)
    report = compare(three_resumes())
    assert report["mode"] == "leave-one-resume-out"
    for held_out, used in zip(["a", "b", "c"], seen[:3]):
        assert held_out not in used
        assert len(used) == 2


def test_fixed_split_tunes_only_on_the_other_resumes(monkeypatch):
    seen = []
    real = evaluation.select_weights

    def spy(train_data, baseline=None, k=5):
        seen.append(set(train_data))
        return real(train_data, baseline, k)

    monkeypatch.setattr(evaluation, "select_weights", spy)
    report = compare(three_resumes(), test_names=["c"])
    assert seen[0] == {"a", "b"}
    assert report["tested_resumes"] == ["c"]
    assert list(report["tuned_weights_per_resume"]) == ["c"]


def test_report_has_all_formulas_and_a_fair_comparison():
    report = compare(three_resumes())
    for label in ["current formula", "semantic only", "tfidf only", "coverage only"]:
        assert label in report["results"]
    assert "tuned weights (tested on unseen resumes)" in report["results"]
    change = report["tuned_vs_current_ndcg"]
    assert change["better"] + change["same"] + change["worse"] == 3
    assert report["recommended_weights"] is not None
    assert "Mode: leave-one-resume-out" in format_report(report)


def test_few_resumes_give_a_warning():
    report = compare(three_resumes())
    assert any("indicative only" in warning for warning in report["warnings"])


def test_one_resume_gives_no_tuned_result():
    report = compare({"a": good_semantic_item()})
    assert report["mode"] == "none"
    assert "tuned weights (tested on unseen resumes)" not in report["results"]
    assert report["recommended_weights"] is None
    assert any("at least 2" in warning for warning in report["warnings"])


def test_load_labels_reads_filled_rows_only(tmp_path):
    path = tmp_path / "anna.csv"
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["job_id", "title", "company", "snippet", "relevance"])
        writer.writerow(["j1", "A", "X", "", "2"])
        writer.writerow(["j2", "B", "X", "", ""])
        writer.writerow(["j3", "C", "X", "", "0"])
    assert load_labels(tmp_path) == {"anna": {"j1": 2, "j3": 0}}


def test_load_labels_rejects_bad_numbers(tmp_path):
    path = tmp_path / "anna.csv"
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["job_id", "title", "company", "snippet", "relevance"])
        writer.writerow(["j1", "A", "X", "", "5"])
    try:
        load_labels(tmp_path)
    except ValueError as error:
        assert "line 2" in str(error)
    else:
        raise AssertionError("bad relevance value was accepted")


def make_saved_jobs(db_path):
    jobs = []
    for i in range(30):
        if i % 2 == 0:
            description = "We need python sql pandas dashboards and reporting " + str(i)
        else:
            description = "We need painting walls ceilings brushes and ladders " + str(i)
        jobs.append(
            {
                "id": "job" + str(i),
                "title": "Data Analyst",
                "company": "Company" + str(i),
                "description": description,
                "link": "",
                "tags": "",
            }
        )
    database.save_jobs(db_path, "data analyst", jobs)


def fill_labels(path, keyword):
    with open(path, newline="") as handle:
        rows = list(csv.reader(handle))
    for row in rows[1:]:
        row[4] = "1" if keyword in row[3] else "0"
    with open(path, "w", newline="") as handle:
        csv.writer(handle).writerows(rows)


def test_whole_flow_from_export_to_report(tmp_path):
    db_path = str(tmp_path / "jobs.db")
    eval_dir = tmp_path / "eval"
    (eval_dir / "resumes").mkdir(parents=True)
    make_saved_jobs(db_path)

    resumes = {
        "anna": ("python sql pandas reporting", "python"),
        "ben": ("sql python dashboards", "python"),
        "cara": ("painting ceilings brushes ladders", "painting"),
    }
    for name, (text, keyword) in resumes.items():
        resume_path = eval_dir / "resumes" / (name + ".txt")
        resume_path.write_text(text)
        out_path, written = evaluation.export_for_labelling(
            resume_path, ["data analyst"], 20, eval_dir, db_path
        )
        assert written == 20
        fill_labels(out_path, keyword)

    data = load_eval_data(eval_dir, db_path)
    assert sorted(data) == ["anna", "ben", "cara"]
    assert data["anna"]["components"].shape[1] == 3

    report = compare(data)
    assert report["mode"] == "leave-one-resume-out"
    current = report["results"]["current formula"]["ndcg"]
    assert current > report["random_order"]["ndcg"]


def test_export_mixes_top_picks_from_every_component_and_random_ones(tmp_path):
    db_path = str(tmp_path / "jobs.db")
    eval_dir = tmp_path / "eval"
    (eval_dir / "resumes").mkdir(parents=True)
    make_saved_jobs(db_path)
    resume_path = eval_dir / "resumes" / "anna.txt"
    resume_path.write_text("python sql pandas reporting")
    out_path, written = evaluation.export_for_labelling(resume_path, ["data analyst"], 12, eval_dir, db_path)
    with open(out_path, newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 12
    assert len({row["job_id"] for row in rows}) == 12
    assert all(row["relevance"] == "" for row in rows)
    assert any("painting" in row["snippet"] for row in rows)
    assert any("python" in row["snippet"] for row in rows)
