import re

SKILLS = [
    "python", "java", "javascript", "sql", "c++", "r programming", "machine learning", "deep learning",
    "data science", "data analysis", "statistics", "pandas", "numpy",
    "matplotlib", "seaborn", "scikit-learn", "tensorflow", "pytorch", "keras", "opencv", "nlp",
    "natural language processing", "computer vision", "generative ai", "llm", "transformers",
    "hugging face", "power bi", "tableau", "excel", "aws", "azure", "gcp", "docker", "kubernetes",
    "git", "github", "flask", "fastapi", "api", "mysql", "mongodb", "postgresql",
    "data visualization", "neural networks", "feature engineering", "model deployment", "spark", "airflow",
    "pyspark", "kafka", "snowflake", "dbt", "databricks", "etl", "bigquery", "redshift", "hadoop", "nosql",
    "terraform", "linux", "bash", "ci/cd", "mlops", "mlflow", "langchain", "rag", "openai",
    "vector database", "scala", "typescript",
    "prompt engineering", "fine-tuning", "embeddings", "spacy", "nltk", "xgboost", "lightgbm", "faiss",
    "pinecone", "chromadb", "streamlit", "scipy", "plotly", "sagemaker", "cuda",
    "react", "node.js", "c#", "html", "css", "graphql", "redis", "elasticsearch",
]


# The letter R cannot be searched like other skills, because a lone "r" appears in many places
# (R&D, "a/r"). It counts only in a skills list ("python, r, sql") or next to the words language,
# programming or studio.
R_LANGUAGE = re.compile(
    r"(?<![\w+.&/'#-])r(?=\s*[,;|)\]]|\.(?:\s|$)|\s*$|\s+(?:language|programming|studio)\b)|\brstudio\b"
)


def find_skills(text):
    text = text.lower()
    found = []
    for skill in SKILLS:
        pattern = r"(?<![a-z0-9+])" + re.escape(skill) + r"(?![a-z0-9+])"
        if re.search(pattern, text):
            found.append(skill)
    if "r programming" not in found and R_LANGUAGE.search(text):
        found.append("r programming")
    return found
