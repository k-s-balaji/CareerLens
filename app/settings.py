import os

DB_PATH = os.environ.get("DB_PATH", "resume_analyzer.db")
MAX_PAGES = int(os.environ.get("MAX_PAGES", "60"))
JOBS_MAX_AGE_HOURS = int(os.environ.get("JOBS_MAX_AGE_HOURS", "24"))

MAX_RESUME_MB = int(os.environ.get("MAX_RESUME_MB", "5"))
MAX_RESUME_BYTES = MAX_RESUME_MB * 1024 * 1024

MAX_YEARS = 3
MIN_SKILLS = 4
TITLE_GAP = 1
NEAR_JOBS = 50
LEARN_TOP = 3
# skills that almost every job uses. They are not used to search for jobs,
# unless the resume has no other skill
COMMON_SKILLS = {"python", "sql", "git", "github", "docker", "api", "linux", "bash", "ci/cd"}
# how many job pages are read for each skill when the roles box is empty
SKILL_SEARCH_PAGES = 2
# a skill search that finds fewer jobs than this makes the screen ask for a role
FEW_JOBS = 10


USE_RELATED_ROLES = os.environ.get("USE_RELATED_ROLES", "true").lower() == "true"
DEFAULT_WEIGHTS = (0.5, 0.2, 0.3)


def read_weights(text):
    try:
        numbers = tuple(float(part) for part in text.split(","))
    except ValueError:
        return DEFAULT_WEIGHTS
    if len(numbers) != 3 or min(numbers) < 0 or abs(sum(numbers) - 1) > 0.01:
        return DEFAULT_WEIGHTS
    return numbers


WEIGHTS = read_weights(os.environ.get("SCORE_WEIGHTS", "0.5,0.2,0.3"))
