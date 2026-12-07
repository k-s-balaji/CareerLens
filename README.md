# CareerLens: A resume-based job finder

Upload your resume and see a list of jobs, sorted from the best match to the weakest. You can type the roles you want. If you leave that box empty, the jobs are found with the skills of your resume. The screen also tells you which skills to learn next.

**Tools used:** FastAPI, Streamlit, SQLite, Hugging Face Transformers, PyTorch, Pytest, Docker, Scikit-learn, Pandas, PyMuPDF.

## How it works

1. On the screen you upload the resume (PDF or TXT). The skills found in it are shown as plain text. You cannot add or remove them. The box "Roles you want" starts empty, nothing is added for you.
2. Which jobs are fetched:
   - **You typed roles:** only those roles are searched (related titles are matched too, see Job title matching below).
   - **The roles box is empty:** Himalayas is searched with the skills of the resume (see Jobs from your resume skills below).
3. FastAPI checks SQLite for saved jobs first. If there are none (or they are older than 24 hours), it fetches them from the Himalayas API and saves them. If the job site stops answering part of the way through, the jobs that were loaded are still used, but they are not saved, and the screen shows a warning.
4. Skills are found in the resume and in every job (see Skill extraction below).
5. The jobs are sorted by how many of their skills you have, from the most to the least (12 of 12, then 11 of 12, then 10 of 12, and so on). Every skill counts the same, common ones too. When two jobs have the same number, the one with the higher Sentence-BERT meaning score comes first. The meaning vector of each job is saved in SQLite, so the next analysis does not need to compute it again. Long resumes and job posts are read in pieces of about 150 words, so the whole text counts and not only the start.
6. A job that lists fewer than 4 skills ("Not enough info") is hidden, because there is too little to compare.
7. The API sends every job. The screen shows **one table** and you choose how many rows to see: 10, 25, 50 or All. The checkbox "Hide jobs asking for more than 3 years of experience" is checked at the start. The screen says how many jobs are shown out of how many were found.
8. The table has these columns: title, company, skills you have (for example "6 of 9"), missing skills, years asked, group and link. The group (Good fit, Almost there or Stretch) is only a label. The order is only by the skills you have.
9. The box "Skills to learn next" comes from your 50 best-matching jobs (see Skill gaps below).

## Jobs from your resume skills

This happens only when the roles box is empty (`app/skill_search.py`):

1. Every skill of your resume is used to search Himalayas, except the common ones (Python, SQL, Git, GitHub, Docker, API, Linux, Bash, CI/CD), because they bring jobs of every kind. The list is `COMMON_SKILLS` in `app/settings.py`, and it is the only place to edit. If your resume has only common skills, those are used. There is no limit on the number of skills. They are searched in the order they first appear in the resume.
2. For each skill the app reads the first 2 pages of Himalayas (`SKILL_SEARCH_PAGES`). Each search is saved in SQLite for 24 hours under its own key, for example `skill:pytorch`, so it is never mixed with a role search. There is a pause of 1 second after each page, so a resume with many skills takes a while the first time and is fast the second time.
3. If one skill search fails, the others go on and the screen shows a warning. If every skill search fails, the API answers "Could not reach the job site".
4. These jobs are not filtered by title. Senior titles and duplicate jobs (the same job found by two skills) are still dropped.
5. If no job is found, the screen asks you to type a role. If fewer than 10 jobs are found (`FEW_JOBS`), the screen shows the jobs and a warning that asks you to type a role, because Himalayas may search by job title more than by skill. I could not check this against the real Himalayas site, so please test with your own resume.

## Skill extraction

Skills come from two sources, and each skill keeps the original wording it was found as:

1. The built-in skill list in `app/skills.py`.
2. The tags that Himalayas sends with each job (`categories` field), after job-title words such as "developer" are removed. A tag counts only when it is a skill in the built-in list. Tags such as "applied ai" or "solutions" describe the job, not a skill, so they are ignored. Otherwise every job would have skills that no resume could match.

Skill names are normalized in `app/normalize.py`: short forms like ML and NLP become the full names, spelling variants like "scikit learn" join the known skill, and different skills such as Java and JavaScript are never merged. "AI" and "artificial intelligence" are not skills on their own, because almost every job post in this field mentions them. The letter R is counted only in a skills list ("Python, R, SQL") or next to "language", "programming" or "RStudio", so "R&D" is not read as a skill.

The ESCO skills API was tried and removed. It does not know most software tools (for example Docker, FastAPI and Tableau) and it added general skills such as communication and English to the recommendations.

## Skill gaps and resume recommendations

Each job in the table shows how many of its skills you have (`skills_have`, for example 6 of 9) and which missing skills are required (`missing_essential`), optional (`missing_optional`) or unclear (`missing_unclear`). A skill is marked required or optional only when the job post gives evidence: a section such as "Requirements" or "Nice to have", or wording next to the skill such as "required", "strong", "a plus" or "preferred". Skills mentioned only in the responsibilities, or without any such wording, stay unclear.

The recommendations are based on your 50 best-matching jobs (the ones with the best three-part score, see Score weights), so skills from jobs far from your profile are ignored. A skill is recommended only if it is missing from your resume, is in the built-in technical list, and is asked by at least 3 of those jobs. Skills that are required most often come first. The list also shows which of your skills are asked most often, as a hint to feature them clearly in your project bullets.

The required or optional detection uses simple rules on the job text, so check a few jobs by hand before trusting it.

## Job title matching

This is used for the roles you type. Searching for "AI/ML Engineer" also matches titles like "Machine Learning Engineer" and "AI Engineer". Related titles (for example "Business Intelligence Analyst" for "Data Analyst") are matched too, using the groups in `app/roles.py`, which you can edit. Each job shows why it matched in the `matched_by` field. Senior titles are removed. Years are read from phrases like "3+ years", "2-4 yrs" or "1 year", and company history such as "founded 10 years ago" is ignored. A job that asks for more than 3 years of experience is a Stretch in the group label, and the screen hides it while the experience checkbox is checked. The title filter is skipped when fewer than 10 titles match, so a narrow search never returns nothing. Set `USE_RELATED_ROLES=false` to turn off related titles.

## Order and score weights

The order of the table is only by the number of skills you have (see How it works), with the Sentence-BERT score as the tie-break.

A second, three-part score is still worked out for every job: `semantic * w1 + tfidf * w2 + coverage * w3`. It is used only to pick your 50 best-matching jobs for the box "Skills to learn next", and by the evaluation tool. The default weights are 0.5, 0.2 and 0.3, and you can change them with `SCORE_WEIGHTS` (three numbers that add up to 1, for example `0.4,0.2,0.4`). These weights are chosen by hand and have not been measured against labelled examples.

## Settings

These can be set as environment variables: `DB_PATH`, `MAX_PAGES` (pages fetched per job title), `JOBS_MAX_AGE_HOURS`, `USE_RELATED_ROLES`, `SCORE_WEIGHTS` and `MAX_RESUME_MB` (default 5). Resumes must be PDF or TXT files.

These can be edited in `app/settings.py`: `COMMON_SKILLS` (the common skills list, skipped when searching with skills), `SKILL_SEARCH_PAGES` (pages read for each skill, 2), `FEW_JOBS` (a skill search with fewer jobs than this asks you to type a role, 10), `MAX_YEARS` (3) and `MIN_SKILLS` (4, jobs with fewer skills are hidden).

## Run it on your computer

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

On Mac or Linux, use `source venv/bin/activate` instead of the second line.

Open two terminals, both inside the project folder with the venv active.

Terminal 1:

```
uvicorn app.main:app --reload
```

Terminal 2:

```
streamlit run streamlit_app.py
```

The API docs open at http://localhost:8000/docs and the app at http://localhost:8501.

## Run the tests

```
pytest
```

The tests use fake job data and a fake embedding function, so they need no internet and no model download.

## Run with Docker

```
docker compose up --build
```

Then open http://localhost:8501. Saved jobs and the downloaded model are kept in Docker volumes.

To run the tests inside the container:

```
docker compose run --rm api pytest
```

## Project files

```
app/main.py           FastAPI endpoints (/analyze, /resume-skills, /jobs, /history, /health)
app/jobs_api.py       fetches jobs from Himalayas
app/database.py       SQLite job cache (role and skill searches), saved job vectors and history
app/cleaning.py       cleans job text, filters titles, reads years needed
app/gaps.py           required or optional skills, job gaps and resume recommendations
app/roles.py          job title matching and related titles
app/skill_search.py   picks the resume skills used to search for jobs when the roles box is empty
app/skills.py         built-in skill list and exact skill finder
app/normalize.py      skill name normalization
app/phrases.py        finds candidate skill phrases in text
app/skill_finder.py   combines the skill list and Himalayas tags
app/skill_model.py    optional Transformers skill matcher
app/embedder.py       Sentence-BERT model run with Transformers and PyTorch, reads long text in pieces
app/scoring.py        the three-part score (TF-IDF, meaning, coverage) and the order of the jobs
app/planner.py        job groups (labels) and learning plan
app/analysis.py       puts everything together
app/table.py          rows of the one table, and the show 10/25/50/All and experience choices
app/settings.py       settings, including the common skills list
app/evaluation.py     helpers for the evaluation tool
app/resume_reader.py  reads PDF or text resumes
evaluate.py           evaluation tool (see app/evaluation.py)
streamlit_app.py      the screen
tests/                Pytest tests
```
