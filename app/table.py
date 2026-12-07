from app import settings

SHOW_CHOICES = ["10", "25", "50", "All"]

EXPERIENCE_CHOICES = ["All", "Fresher (0 yrs)", "1-3 years", "3+ years"]

TABLE_COLUMNS = [
    "Title", "Company", "Skills You Have", "Missing Skills", "Years Asked", "Group", "Link",
]


def filter_by_experience(cards, exp_filter="All"):
    """Filters job cards by the selected experience range."""
    if exp_filter == "Fresher (0 yrs)":
        return [card for card in cards if card["years"] == 0]
    if exp_filter == "1-3 years":
        return [card for card in cards if 1 <= card["years"] <= 3]
    if exp_filter == "3+ years":
        return [card for card in cards if card["years"] > 3]
    return list(cards)


def pick_jobs(cards, hide_long=True, show_count="25"):
    """Chooses the jobs to show in the one table.

    Returns (jobs to show, how many jobs were found, how many were hidden for asking too many years).
    The jobs keep the order they came in (fewest missing skills first).
    """
    if hide_long:
        kept = [card for card in cards if card["years"] <= settings.MAX_YEARS]
    else:
        kept = list(cards)
    hidden = len(cards) - len(kept)
    if show_count == "All":
        return kept, len(kept), hidden
    return kept[: int(show_count)], len(kept), hidden


def table_rows(cards):
    """One row for each job, with Title-Cased columns for the table."""
    rows = []
    for card in cards:
        rows.append(
            {
                "Title": card["title"],
                "Company": card["company"],
                "Skills You Have": card["skills_have"],
                "Missing Skills": ", ".join(card["missing"]),
                "Years Asked": card["years"],
                "Group": card["group"],
                "Link": card["link"],
            }
        )
    return rows


# colored label for each group, used in the table on the screen
GROUP_BADGES = {
    "Apply Now": "🟢 Apply Now",
    "Quick Upskill": "🟡 Quick Upskill",
    "Long-Term Target": "🔴 Long-Term Target",
    "Not enough info": "⚪ Not enough info",
}

# columns shown on the screen (the CSV download keeps TABLE_COLUMNS)
SCREEN_COLUMNS = [
    "Title", "Company", "Missing Skills", "Years Asked", "Group", "Link",
]


def role_dot(percent):
    """Green dot for 70 and above, orange for 40 and above, red below 40."""
    # 70 or more is a strong match
    if percent >= 70:
        return "🟢"
    # 40 to 69 is a middle match
    if percent >= 40:
        return "🟠"
    # below 40 is a weak match
    return "🔴"


def screen_rows(cards):
    """One row for each job, made for the screen (colored group, ❗ on required missing skills)."""
    # we collect the rows here
    rows = []
    # go through the jobs one by one
    for card in cards:
        # skills the job clearly requires (older cards may not have this key)
        required = set(card.get("missing_essential", []))
        # put a ❗ before each missing skill that is required
        missing = [("❗" + skill) if skill in required else skill for skill in card["missing"]]
        # add the finished row
        rows.append(
            {
                "Title": card["title"],
                "Company": card["company"],
                "Missing Skills": ", ".join(missing),
                "Years Asked": card["years"],
                # an unknown group name is shown as it is
                "Group": GROUP_BADGES.get(card["group"], card["group"]),
                "Link": card["link"],
            }
        )
    # give back all the rows
    return rows
