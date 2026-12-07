import re

from app import settings
from app.cleaning import clean


def skills_to_search(resume_skills, resume_text):
    """The skills used to search for jobs when the roles box is empty.

    Every skill of the resume is used, except the common ones (see COMMON_SKILLS in settings.py),
    because they bring jobs of every kind. The common ones are used only when the resume has nothing else.
    The skills come in the order they first appear in the resume. There is no limit.
    """
    text = clean(resume_text)

    def first_place(skill):
        pattern = r"(?<![a-z0-9+])" + re.escape(skill) + r"(?![a-z0-9+])"
        match = re.search(pattern, text)
        # a skill that is not found by its own name goes to the end
        return match.start() if match else len(text)

    unique = list(dict.fromkeys(resume_skills))
    special = [skill for skill in unique if skill not in settings.COMMON_SKILLS]
    chosen = special or [skill for skill in unique if skill in settings.COMMON_SKILLS]
    # sorted keeps the order of the list when two skills have the same place
    return sorted(chosen, key=first_place)
