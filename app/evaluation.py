import csv
import logging
import math
import random
from pathlib import Path

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app import database, embedder, settings
from app.cleaning import build_jobs_table, clean
from app.scoring import coverage_score, tfidf_scores
from app.skill_finder import extract_skills

log = logging.getLogger(__name__)

COMPONENTS = ["semantic", "tfidf", "coverage"]
FORMULAS = {
    "semantic only": (1.0, 0.0, 0.0),
    "tfidf only": (0.0, 1.0, 0.0),
    "coverage only": (0.0, 0.0, 1.0),
}


def precision_at_k(relevance, k=5):
    top = relevance[:k]
    if not top:
        return 0.0
    return sum(1 for r in top if r >= 1) / len(top)


def recall_at_k(relevance, k=5):
    total = sum(1 for r in relevance if r >= 1)
    if total == 0:
        return None
    return sum(1 for r in relevance[:k] if r >= 1) / total


def dcg(relevance, k=5):
    return sum((2 ** r - 1) / math.log2(i + 2) for i, r in enumerate(relevance[:k]))


def ndcg_at_k(relevance, k=5):
    ideal = dcg(sorted(relevance, reverse=True), k)
    if ideal == 0:
        return None
    return dcg(relevance, k) / ideal


def rank_order(components, weights):
    scores = np.asarray(components) @ np.asarray(weights)
    return np.argsort(-scores, kind="stable")


def score_one(item, weights, k=5):
    order = rank_order(item["components"], weights)
    relevance = [int(item["relevance"][i]) for i in order]
    return {
        "precision": precision_at_k(relevance, k),
        "recall": recall_at_k(relevance, k),
        "ndcg": ndcg_at_k(relevance, k),
    }


def evaluate_ranking(data, weights, k=5):
    return {name: score_one(item, weights, k) for name, item in data.items()}


def average(rows, metric):
    values = [row[metric] for row in rows.values() if row[metric] is not None]
    if not values:
        return None
    return sum(values) / len(values)


def weight_grid(step=0.1):
    steps = int(round(1 / step))
    grid = []
    for first in range(steps + 1):
        for second in range(steps + 1 - first):
            third = steps - first - second
            grid.append((first / steps, second / steps, third / steps))
    return grid


def select_weights(train_data, baseline=None, k=5):
    baseline = baseline or settings.DEFAULT_WEIGHTS
    best_key = None
    best_weights = None
    for weights in weight_grid():
        rows = evaluate_ranking(train_data, weights, k)
        ndcg = round(average(rows, "ndcg") or 0.0, 6)
        precision = round(average(rows, "precision") or 0.0, 6)
        distance = sum(abs(w - b) for w, b in zip(weights, baseline))
        key = (ndcg, precision, -distance)
        if best_key is None or key > best_key:
            best_key = key
            best_weights = weights
    return best_weights


def random_baseline(data, k=5, tries=200, seed=0):
    rng = random.Random(seed)
    precisions = []
    ndcgs = []
    for item in data.values():
        relevance = [int(r) for r in item["relevance"]]
        for _ in range(tries):
            shuffled = relevance[:]
            rng.shuffle(shuffled)
            precisions.append(precision_at_k(shuffled, k))
            value = ndcg_at_k(shuffled, k)
            if value is not None:
                ndcgs.append(value)
    return {
        "precision": sum(precisions) / len(precisions) if precisions else None,
        "ndcg": sum(ndcgs) / len(ndcgs) if ndcgs else None,
    }


def summarize(rows):
    return {metric: average(rows, metric) for metric in ("precision", "recall", "ndcg")}


def compare(data, test_names=None, baseline=None, k=5):
    baseline = tuple(baseline or settings.DEFAULT_WEIGHTS)
    names = sorted(data)
    report = {
        "resumes": names,
        "labelled_jobs": {name: len(data[name]["relevance"]) for name in names},
        "k": k,
        "baseline_weights": baseline,
        "warnings": [],
    }

    if len(names) < 5:
        report["warnings"].append(
            "Only " + str(len(names)) + " resumes with labels. Results are indicative only; aim for 5 or more."
        )

    rows = {"current formula": evaluate_ranking(data, baseline, k)}
    for label, weights in FORMULAS.items():
        rows[label] = evaluate_ranking(data, weights, k)
    report["random_order"] = random_baseline(data, k)

    if len(names) < 2:
        report["mode"] = "none"
        report["warnings"].append(
            "Tuned weights need at least 2 labelled resumes. Tuning on the same resume that is "
            "tested would hide overfitting, so no tuned result is reported."
        )
        report["tuned_weights_per_resume"] = {}
        report["recommended_weights"] = None
    else:
        picks = {}
        if test_names:
            test_names = [name for name in test_names if name in data]
            train = {name: data[name] for name in names if name not in test_names}
            if not train or not test_names:
                raise ValueError("The test split needs at least one training resume and one test resume.")
            chosen = select_weights(train, baseline, k)
            picks = {name: chosen for name in test_names}
            report["mode"] = "fixed split (tuned on " + ", ".join(sorted(train)) + ")"
        else:
            for held_out in names:
                train = {name: data[name] for name in names if name != held_out}
                picks[held_out] = select_weights(train, baseline, k)
            report["mode"] = "leave-one-resume-out"

        tested = sorted(picks)
        tuned_rows = {name: score_one(data[name], picks[name], k) for name in tested}
        current_rows = {name: rows["current formula"][name] for name in tested}
        rows["tuned weights (tested on unseen resumes)"] = tuned_rows
        report["tuned_weights_per_resume"] = picks
        report["tested_resumes"] = tested
        report["current_formula_on_tested_resumes"] = summarize(current_rows)

        better = same = worse = 0
        for name in tested:
            before = current_rows[name]["ndcg"]
            after = tuned_rows[name]["ndcg"]
            if before is None or after is None:
                continue
            if after > before + 1e-9:
                better += 1
            elif after < before - 1e-9:
                worse += 1
            else:
                same += 1
        report["tuned_vs_current_ndcg"] = {"better": better, "same": same, "worse": worse}
        report["recommended_weights"] = select_weights(data, baseline, k)

    report["results"] = {label: summarize(value) for label, value in rows.items()}
    report["per_resume"] = rows
    return report


def format_report(report):
    k = report["k"]
    lines = []
    lines.append("Evaluation report")
    lines.append("Mode: " + report["mode"])
    lines.append("Resumes: " + ", ".join(report["resumes"]))
    lines.append("Labelled jobs per resume: " + str(report["labelled_jobs"]))
    lines.append("")
    lines.append("Formula | Precision@" + str(k) + " | Recall@" + str(k) + " | NDCG@" + str(k))
    lines.append("--- | --- | --- | ---")

    def show(value):
        return "n/a" if value is None else format(value, ".3f")

    for label, values in report["results"].items():
        lines.append(
            label + " | " + show(values["precision"]) + " | " + show(values["recall"]) + " | " + show(values["ndcg"])
        )
    random_values = report["random_order"]
    lines.append(
        "random order (average) | " + show(random_values["precision"]) + " | - | " + show(random_values["ndcg"])
    )

    if report.get("tested_resumes"):
        current = report["current_formula_on_tested_resumes"]
        tuned = report["results"]["tuned weights (tested on unseen resumes)"]
        lines.append("")
        lines.append("Fair comparison on the same unseen resumes (" + ", ".join(report["tested_resumes"]) + "):")
        lines.append(
            "current formula NDCG@" + str(k) + " " + show(current["ndcg"])
            + " vs tuned weights " + show(tuned["ndcg"])
        )
        change = report["tuned_vs_current_ndcg"]
        lines.append(
            "Per resume: tuned better on " + str(change["better"]) + ", same on "
            + str(change["same"]) + ", worse on " + str(change["worse"])
        )
        lines.append("Weights picked for each tested resume (semantic, tfidf, coverage):")
        for name, weights in report["tuned_weights_per_resume"].items():
            lines.append("  " + name + ": " + str(weights))

    if report.get("recommended_weights"):
        lines.append("")
        lines.append(
            "Weights tuned on all labelled resumes (semantic, tfidf, coverage): "
            + str(report["recommended_weights"])
        )
        lines.append("These were not tested on unseen data. To use them, set SCORE_WEIGHTS to these numbers.")

    for warning in report["warnings"]:
        lines.append("")
        lines.append("Warning: " + warning)
    return "\n".join(lines)


def read_resume_file(path):
    from app.resume_reader import read_resume

    return read_resume(path.name, path.read_bytes())


def find_resume_file(eval_dir, name):
    for path in sorted((Path(eval_dir) / "resumes").glob(name + ".*")):
        return path
    return None


def load_labels(labels_dir):
    labels = {}
    for path in sorted(Path(labels_dir).glob("*.csv")):
        found = {}
        with open(path, newline="", encoding="utf-8") as handle:
            for line_number, row in enumerate(csv.DictReader(handle), start=2):
                value = (row.get("relevance") or "").strip()
                if not value:
                    continue
                if value not in ("0", "1", "2"):
                    raise ValueError(path.name + " line " + str(line_number) + ": relevance must be 0, 1 or 2")
                found[row["job_id"]] = int(value)
        if found:
            labels[path.stem] = found
    return labels


def component_scores(resume_text, jobs, my_skills, job_vectors):
    texts = list(jobs["text"])
    resume_vector = embedder.embed_texts([resume_text])
    return np.column_stack(
        [
            cosine_similarity(resume_vector, job_vectors)[0],
            tfidf_scores(resume_text, texts),
            [coverage_score(skills, my_skills) for skills in jobs["skills"]],
        ]
    )


def prepare_jobs(rows, roles=None, strict_titles=False, drop_seniors=False):
    jobs = build_jobs_table(rows, roles or [], strict_titles=strict_titles, drop_seniors=drop_seniors)
    if jobs.empty:
        return jobs
    jobs["skills"] = [extract_skills(text, tags) for text, tags in zip(jobs["text"], jobs["tags"])]
    return jobs

def load_eval_data(eval_dir, db_path=None):
    db_path = db_path or settings.DB_PATH
    eval_dir = Path(eval_dir)
    labels = load_labels(eval_dir / "labels")
    if not labels:
        raise ValueError("No filled label files found in " + str(eval_dir / "labels"))

    rows = database.get_all_jobs(db_path)
    jobs = prepare_jobs(rows)
    if jobs.empty:
        raise ValueError("No saved jobs found. Run the app once to save jobs first.")
    job_vectors = embedder.embed_texts(list(jobs["text"]))
    position = {job_id: i for i, job_id in enumerate(jobs["id"])}

    data = {}
    for name, found in sorted(labels.items()):
        resume_file = find_resume_file(eval_dir, name)
        if resume_file is None:
            log.warning("No resume file named %s in %s, skipping", name, eval_dir / "resumes")
            continue
        usable = [job_id for job_id in sorted(found) if job_id in position]
        missing = len(found) - len(usable)
        if missing:
            log.warning("%s: %d labelled jobs are no longer in the saved jobs, skipped", name, missing)
        relevance = [found[job_id] for job_id in usable]
        if not any(r >= 1 for r in relevance):
            log.warning("%s has no relevant jobs among its labels, skipped", name)
            continue

        resume_text = clean(read_resume_file(resume_file))
        my_skills = set(extract_skills(resume_text))
        everything = component_scores(resume_text, jobs, my_skills, job_vectors)
        data[name] = {
            "job_ids": usable,
            "relevance": np.array(relevance),
            "components": everything[[position[job_id] for job_id in usable]],
        }
    if not data:
        raise ValueError("None of the label files could be used. Check the warnings above.")
    return data


def export_for_labelling(resume_path, roles, count, eval_dir, db_path=None, seed=42):
    db_path = db_path or settings.DB_PATH
    eval_dir = Path(eval_dir)
    resume_path = Path(resume_path)

    rows = database.get_all_jobs(db_path)
    jobs = prepare_jobs(rows, roles, strict_titles=True, drop_seniors=True)
    if jobs.empty:
        raise ValueError("No saved jobs match those roles. Run the app once with them first.")

    resume_text = clean(read_resume_file(resume_path))
    my_skills = set(extract_skills(resume_text))
    job_vectors = embedder.embed_texts(list(jobs["text"]))
    scores = component_scores(resume_text, jobs, my_skills, job_vectors)

    count = min(count, len(jobs))
    per_component = max(1, count // 6)
    picked = []
    for column in range(scores.shape[1]):
        for index in np.argsort(-scores[:, column], kind="stable")[:per_component]:
            if int(index) not in picked:
                picked.append(int(index))
    rng = random.Random(seed)
    rest = [i for i in range(len(jobs)) if i not in picked]
    rng.shuffle(rest)
    picked = (picked + rest)[:count]
    rng.shuffle(picked)

    out_dir = eval_dir / "labels"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / (resume_path.stem + ".csv")
    with open(out_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["job_id", "title", "company", "snippet", "relevance"])
        for index in picked:
            job = jobs.iloc[index]
            snippet = job["text"][:300]
            writer.writerow([job["id"], job["title"], job["company"], snippet, ""])
    return out_path, len(picked)
