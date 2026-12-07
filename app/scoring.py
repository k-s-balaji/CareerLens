from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app import embedder, settings


def tfidf_scores(resume_text, job_texts):
    job_texts = list(job_texts)
    vectorizer = TfidfVectorizer(stop_words="english").fit(job_texts + [resume_text])
    resume_vector = vectorizer.transform([resume_text])
    job_vectors = vectorizer.transform(job_texts)
    return cosine_similarity(resume_vector, job_vectors)[0]


def meaning_scores(resume_text, job_texts, job_vectors=None):
    if job_vectors is None:
        job_vectors = embedder.embed_documents(list(job_texts))
    resume_vector = embedder.embed_documents([resume_text])
    return cosine_similarity(resume_vector, job_vectors)[0]


def coverage_score(job_skills, my_skills):
    return len(set(job_skills) & set(my_skills)) / (len(job_skills) + 3)


def final_score(meaning, tfidf, coverage, weights=None):
    w_meaning, w_tfidf, w_coverage = weights or settings.WEIGHTS
    return w_meaning * meaning + w_tfidf * tfidf + w_coverage * coverage


def score_jobs(jobs, resume_text, my_skills, job_vectors=None, weights=None):
    jobs = jobs.copy()
    texts = list(jobs["text"])
    jobs["tfidf"] = tfidf_scores(resume_text, texts)
    jobs["semantic"] = meaning_scores(resume_text, texts, job_vectors)
    jobs["coverage"] = jobs["skills"].apply(lambda skills: coverage_score(skills, my_skills))
    jobs["final"] = final_score(jobs["semantic"], jobs["tfidf"], jobs["coverage"], weights)
    return jobs


def count_skills_have(job_skills, my_skills):
    """How many of the skills the job asks for are on the resume."""
    return len(set(job_skills) & set(my_skills))


def count_skills_missing(job_skills, my_skills):
    """How many of the skills the job asks for are missing from the resume."""
    return len(set(job_skills) - set(my_skills))


def order_by_skills_have(jobs, my_skills):
    """Sorts jobs by fewest missing skills first (0 missing, 1 missing, 2 missing, ...),
    then most skills you have, then Sentence-BERT semantic score.
    """
    jobs = jobs.copy()
    jobs["have"] = jobs["skills"].apply(lambda skills: count_skills_have(skills, my_skills))
    jobs["missing_count"] = jobs["skills"].apply(lambda skills: count_skills_missing(skills, my_skills))
    return jobs.sort_values(["missing_count", "have", "semantic"], ascending=[True, False, False])
