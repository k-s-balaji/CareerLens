from app import settings
from app.table import (
    EXPERIENCE_CHOICES,
    GROUP_BADGES,
    SCREEN_COLUMNS,
    SHOW_CHOICES,
    TABLE_COLUMNS,
    role_dot,
    filter_by_experience,
    pick_jobs,
    screen_rows,
    table_rows,
)


def make_cards(count, years=0):
    return [
        {
            "title": "Job " + str(i),
            "company": "Company " + str(i),
            "skills_have": 3,
            "missing": ["tableau", "spark"],
            "years": years,
            "group": "Quick Upskill",
            "link": "https://example.com/" + str(i),
        }
        for i in range(count)
    ]


def test_the_show_choices_are_ten_twenty_five_fifty_and_all():
    assert SHOW_CHOICES == ["10", "25", "50", "All"]


def test_experience_choices():
    assert EXPERIENCE_CHOICES == ["All", "Fresher (0 yrs)", "1-3 years", "3+ years"]


def test_filter_by_experience():
    cards = make_cards(2, years=0) + make_cards(3, years=2) + make_cards(1, years=5)
    assert len(filter_by_experience(cards, "All")) == 6
    assert len(filter_by_experience(cards, "Fresher (0 yrs)")) == 2
    assert len(filter_by_experience(cards, "1-3 years")) == 3
    assert len(filter_by_experience(cards, "3+ years")) == 1


def test_the_table_has_one_row_per_job_and_these_columns():
    rows = table_rows(make_cards(2))
    assert len(rows) == 2
    assert list(rows[0]) == TABLE_COLUMNS
    assert TABLE_COLUMNS == [
        "Title", "Company", "Skills You Have", "Missing Skills", "Years Asked", "Group", "Link",
    ]
    assert "points" not in TABLE_COLUMNS
    assert "points" not in rows[0]
    assert rows[0]["Skills You Have"] == 3
    assert rows[0]["Missing Skills"] == "tableau, spark"
    assert rows[0]["Group"] == "Quick Upskill"


def test_show_ten_twenty_five_fifty_or_all():
    cards = make_cards(60)
    assert len(pick_jobs(cards, True, "10")[0]) == 10
    assert len(pick_jobs(cards, True, "25")[0]) == 25
    assert len(pick_jobs(cards, True, "50")[0]) == 50
    assert len(pick_jobs(cards, True, "All")[0]) == 60


def test_the_order_of_the_jobs_is_not_changed():
    cards = make_cards(5)
    shown, found, hidden = pick_jobs(cards, True, "All")
    assert [card["title"] for card in shown] == [card["title"] for card in cards]


def test_found_counts_all_jobs_not_only_the_ones_shown():
    shown, found, hidden = pick_jobs(make_cards(60), True, "10")
    assert (len(shown), found, hidden) == (10, 60, 0)


def test_jobs_asking_for_more_than_three_years_are_hidden_when_checked():
    cards = make_cards(3) + make_cards(2, years=settings.MAX_YEARS + 1)
    shown, found, hidden = pick_jobs(cards, True, "All")
    assert (len(shown), found, hidden) == (3, 3, 2)
    assert all(card["years"] <= 3 for card in shown)


def test_a_job_asking_for_exactly_three_years_stays():
    shown, found, hidden = pick_jobs(make_cards(2, years=3), True, "All")
    assert len(shown) == 2


def test_all_jobs_are_shown_when_the_box_is_not_checked():
    cards = make_cards(3) + make_cards(2, years=5)
    shown, found, hidden = pick_jobs(cards, False, "All")
    assert (len(shown), found, hidden) == (5, 5, 0)


def test_group_badges_cover_every_group_name():
    assert GROUP_BADGES == {
        "Apply Now": "🟢 Apply Now",
        "Quick Upskill": "🟡 Quick Upskill",
        "Long-Term Target": "🔴 Long-Term Target",
        "Not enough info": "⚪ Not enough info",
    }


def test_role_dot_changes_at_forty_and_seventy():
    assert role_dot(100) == "🟢"
    assert role_dot(70) == "🟢"
    assert role_dot(69) == "🟠"
    assert role_dot(40) == "🟠"
    assert role_dot(39) == "🔴"
    assert role_dot(0) == "🔴"


def test_screen_rows_have_the_screen_columns_and_colored_group():
    rows = screen_rows(make_cards(2))
    assert len(rows) == 2
    assert list(rows[0]) == SCREEN_COLUMNS
    assert rows[0]["Group"] == "🟡 Quick Upskill"
    assert rows[0]["Missing Skills"] == "tableau, spark"
    # these two columns are not on the screen table any more
    assert "Match" not in rows[0]
    assert "Skills You Have" not in rows[0]


def test_screen_rows_mark_required_missing_skills_with_an_exclamation():
    cards = make_cards(1)
    cards[0]["missing_essential"] = ["spark"]
    assert screen_rows(cards)[0]["Missing Skills"] == "tableau, ❗spark"


def test_screen_rows_keep_an_unknown_group_name_as_it_is():
    cards = make_cards(1)
    cards[0]["group"] = "Something New"
    assert screen_rows(cards)[0]["Group"] == "Something New"


def test_table_rows_for_the_csv_are_not_changed():
    rows = table_rows(make_cards(1))
    assert list(rows[0]) == TABLE_COLUMNS
    assert rows[0]["Group"] == "Quick Upskill"
