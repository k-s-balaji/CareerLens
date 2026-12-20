# 🔍 CareerLens: A resume-based job finder

Upload your resume and see live remote jobs, the skills you are missing, and what to learn next.

## Screenshots

**Home**

![Home screen](screenshots/Home.png)

**Analyzing**

![Analyzing a resume](screenshots/Analyzing.png)

**Results**

![Results](screenshots/Result.png)

## Features

- **Jobs:** one table with missing skills, years asked and an Apply link. Filter by experience or download it as CSV. ❗ marks a missing skill the job requires.
- **Skills to Learn:** the skills most often missing from your 50 best-matching jobs.
- **Roles:** how closely your skills match each role.
- **Search with or without a role:** type the roles you want, or leave the box empty to search using the skills in your resume.

## Job groups

The rules are checked in this order:

| Group | Rule |
| --- | --- |
| 🔴 Long-Term Target | Asks for more than 3 years |
| 🟢 Apply Now | You have 70% or more of the skills |
| 🟡 Quick Upskill | 2 or fewer skills missing |
| 🔴 Long-Term Target | Everything else |

## How it works

1. Skills are read from your resume (PDF or TXT) using a built-in skill list.
2. Jobs are fetched from the Himalayas job API and saved in SQLite for 24 hours.
3. Jobs with senior-level titles and repeated jobs are removed.
4. Each job gets a score from Sentence-BERT similarity (50%), TF-IDF similarity (20%) and skill overlap (30%). This score picks the 50 best matches used for skill advice.
5. The jobs table is sorted by fewest missing skills. Jobs that list fewer than 4 skills are hidden.

## Evaluation

The ranking was tested with leave-one-resume-out evaluation on 3 resumes, with 30 labelled jobs each (90 in total). Each job is labelled 0 (not relevant), 1 (partly relevant) or 2 (good fit for a fresher).

| Formula | Precision@5 | NDCG@5 |
| --- | --- | --- |
| Current formula (50/20/30) | 0.667 | 0.419 |
| Semantic only | 0.600 | 0.351 |
| TF-IDF only | 0.600 | 0.366 |
| Skill coverage only | 0.600 | 0.367 |
| Tuned weights (tested on unseen resumes) | 0.600 | 0.298 |
| Random order (average) | 0.493 | 0.279 |

- The combined formula beat every single signal and beat random order.
- Weights tuned on the other resumes did not do better on unseen resumes, so the hand-set weights were kept.

The full output is in `eval/report.txt`.

## Tech stack

Python, FastAPI, Streamlit, SQLite, Hugging Face Transformers, PyTorch, Scikit-learn, Pandas, PyMuPDF, Pytest, Docker

## Run locally

```bash
git clone https://github.com/k-s-balaji/CareerLens.git
cd CareerLens
python -m venv venv
# Windows (on Mac or Linux use: source venv/bin/activate)
venv\Scripts\activate
pip install -r requirements.txt
```

Start the backend:

```bash
uvicorn app.main:app
```

In a second terminal (with the same environment active), start the screen:

```bash
streamlit run streamlit_app.py
```

Open http://localhost:8501. The first search can take a minute or more.

If you see "database is locked", move the project out of OneDrive or set `DB_PATH` to another folder.

## Run with Docker

```bash
docker compose up --build
```

Then open http://localhost:8501.

## Tests

```bash
pytest
```

The tests use fake job data, so they need no internet or model download.

## Project structure

```
streamlit_app.py     screen
evaluate.py          ranking evaluation report
eval/report.txt      saved evaluation results
app/main.py          API endpoints
app/jobs_api.py      job fetching
app/database.py      SQLite cache
app/skills.py        skill list
app/scoring.py       scoring and sorting
app/planner.py       job groups
app/gaps.py          missing skills
app/table.py         table rows and filters
app/settings.py      settings
tests/               14 pytest tests (logic, and API with a fake job site)
```