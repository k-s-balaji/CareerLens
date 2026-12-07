# CareerLens: A resume-based job finder

Upload your resume and get live jobs ranked by how well your skills match, the skills you should learn next, and the roles that fit you. Type the roles you want, or leave the box empty to search with the skills found in your resume.

**Tools used:** FastAPI, Streamlit, SQLite, Hugging Face Transformers, PyTorch, Scikit-learn, Pandas, PyMuPDF, Pytest, Docker.

## Screenshots

**Home screen**

![Home screen](screenshots/Home.png)

**Analyzing a resume with a target role**

![Analyzing a resume](screenshots/Analyzing.png)

**Results: ranked jobs, missing skills and groups**

![Results](screenshots/Result.png)

## What you get

- **Jobs tab:** one table of ranked jobs with the missing skills, years asked and an Apply link. Filter by experience and download the table as CSV. A ❗ before a skill means the job requires it.
- **Groups:** 🟢 Apply Now (70% or more of the skills), 🟡 Quick Upskill (2 or fewer missing), 🔴 Long-Term Target (bigger gap, or more than 3 years asked).
- **Skills to Learn tab:** the skills missing most often across your 50 best-matching jobs.
- **Roles tab:** how closely your resume matches each role, with a colored dot and a bar.

## How it works

1. The resume (PDF or TXT) is read and its skills are found with a built-in skill list.
2. Jobs come from the Himalayas job API. FastAPI saves them in SQLite for 24 hours, so a repeated search is fast.
3. Each job is compared with your resume. Jobs are ordered by how many of their skills you have, with Sentence-BERT similarity as the tie-break.
4. The Skills to Learn tab is built from the 50 best-matching jobs.

Limits: the required or optional skill detection uses simple text rules, and the score weights were chosen by hand, not measured.

## Run it on your computer

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

On Mac or Linux, use `source venv/bin/activate` instead of the second line. Then open two terminals in the project folder.

Terminal 1 (backend):

```
uvicorn app.main:app
```

Terminal 2 (screen):

```
streamlit run streamlit_app.py
```

Open http://localhost:8501. The first search for a role can take a minute or more because the jobs are loaded page by page. After that it is saved and fast.

If the database shows "database is locked", keep the project outside a OneDrive folder, or set `DB_PATH` to a path outside it.

## Run with Docker

```
docker compose up --build
```

Then open http://localhost:8501.

## Run the tests

```
pytest
```

The tests use fake job data, so they need no internet and no model download.

## Main files

```
streamlit_app.py     the screen
app/main.py          FastAPI endpoints
app/jobs_api.py      fetches jobs from Himalayas
app/database.py      SQLite cache for jobs and saved vectors
app/skills.py        built-in skill list
app/scoring.py       job scoring and order
app/gaps.py          missing skills and recommendations
app/table.py         table rows and filters
app/settings.py      settings
tests/               Pytest tests
```
