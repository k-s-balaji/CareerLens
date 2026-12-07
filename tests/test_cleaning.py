from app.cleaning import build_jobs_table, clean, title_matches, years_needed


def make_job(job_id, title, company="Acme", description=""):
    return {"id": job_id, "title": title, "company": company, "description": description, "link": ""}


def test_clean_removes_html_and_lowercases():
    assert clean("<p>Hello   <b>WORLD</b></p>") == "hello world"


def test_years_needed_reads_the_biggest_number():
    assert years_needed("we need 3+ years of python and 5 years of sql") == 5


def test_years_needed_is_zero_when_nothing_is_written():
    assert years_needed("fresh graduates are welcome") == 0


def test_years_needed_ignores_silly_numbers():
    assert years_needed("we have been around for 40 years") == 0


def test_years_needed_reads_a_single_year():
    assert years_needed("1 year of experience with sql") == 1
    assert years_needed("2-4 yrs in analytics") == 2


def test_years_needed_ignores_company_history():
    assert years_needed("founded 10 years ago, we are growing") == 0
    assert years_needed("a 12 year old company in business for 12 years") == 0
    assert years_needed("we are in business for 12 years. you need 2 years of sql") == 2


def test_title_matches_the_role_we_typed():
    assert title_matches("Junior Data Analyst", ["data analyst"])


def test_title_does_not_match_other_roles():
    assert not title_matches("Data Engineer", ["data analyst"])


def test_machine_learning_and_ml_are_the_same():
    assert title_matches("Machine Learning Engineer", ["ml engineer"])


def test_build_jobs_table_drops_seniors_and_duplicates():
    rows = [
        make_job("1", "Senior Data Analyst"),
        make_job("2", "Data Analyst", description="needs 2 years of sql"),
        make_job("2", "Data Analyst", description="needs 2 years of sql"),
    ]
    jobs = build_jobs_table(rows, ["data analyst"])
    assert len(jobs) == 1
    assert jobs.loc[0, "years"] == 2
    assert "sql" in jobs.loc[0, "text"]


def test_build_jobs_table_with_no_rows_is_empty():
    assert build_jobs_table([], ["data analyst"]).empty


def test_same_posting_with_small_title_changes_is_kept_once():
    rows = [
        make_job("1", "AI Trainer (ML Engineering)", company="Xperteez"),
        make_job("2", "AI Trainer (ML Engineering), Remote - Contract", company="Xperteez"),
        make_job("3", "\U0001F30E AI Trainer (ML Engineering), Remote- Contract", company="Xperteez"),
    ]
    jobs = build_jobs_table(rows, ["ml engineer"])
    assert len(jobs) == 1


def test_same_title_at_different_companies_is_kept():
    rows = [
        make_job("1", "AI Trainer (ML Engineering)", company="Xperteez"),
        make_job("2", "AI Trainer (ML Engineering)", company="micro1"),
    ]
    assert len(build_jobs_table(rows, ["ml engineer"])) == 2


def test_different_jobs_at_one_company_are_kept():
    rows = [
        make_job("1", "Junior Machine Learning Engineer", company="Xperteez"),
        make_job("2", "ML Engineer (MSc. or PhD)", company="Xperteez"),
    ]
    assert len(build_jobs_table(rows, ["ml engineer"])) == 2
