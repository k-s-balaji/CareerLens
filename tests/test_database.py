import sqlite3

from app import database


def make_jobs(count):
    return [
        {
            "id": "job" + str(i),
            "title": "Data Analyst",
            "company": "Acme",
            "description": "sql",
            "link": "https://example.com/" + str(i),
        }
        for i in range(count)
    ]


def test_saved_jobs_can_be_read_back(tmp_path):
    path = str(tmp_path / "test.db")
    database.save_jobs(path, "Data Analyst", make_jobs(3))
    assert len(database.get_saved_jobs(path, "data analyst")) == 3


def test_unknown_role_has_no_jobs(tmp_path):
    path = str(tmp_path / "test.db")
    assert database.get_saved_jobs(path, "chef") == []


def test_saving_again_replaces_the_old_jobs(tmp_path):
    path = str(tmp_path / "test.db")
    database.save_jobs(path, "data analyst", make_jobs(3))
    database.save_jobs(path, "data analyst", make_jobs(1))
    assert len(database.get_saved_jobs(path, "data analyst")) == 1


def test_old_jobs_are_not_returned(tmp_path):
    path = str(tmp_path / "test.db")
    database.save_jobs(path, "data analyst", make_jobs(2))
    conn = sqlite3.connect(path)
    conn.execute("UPDATE jobs SET saved_at = '2020-01-01T00:00:00+00:00'")
    conn.commit()
    conn.close()
    assert database.get_saved_jobs(path, "data analyst", max_age_hours=24) == []


def test_analyses_are_saved_newest_first(tmp_path):
    path = str(tmp_path / "test.db")
    counts = {"Apply Now": 2, "Quick Upskill": 3, "Long-Term Target": 5}
    database.save_analysis(path, ["data analyst"], ["python", "sql"], counts)
    database.save_analysis(path, ["ml engineer"], ["python"], counts)
    history = database.list_analyses(path)
    assert len(history) == 2
    assert history[0]["roles"] == "ml engineer"
    assert history[0]["jobs_checked"] == 10


def test_tags_are_saved_and_read_back(tmp_path):
    path = str(tmp_path / "test.db")
    jobs = make_jobs(1)
    jobs[0]["tags"] = "Python-Developer|Machine-Learning"
    database.save_jobs(path, "data analyst", jobs)
    saved = database.get_saved_jobs(path, "data analyst")
    assert saved[0]["tags"] == "Python-Developer|Machine-Learning"


def test_old_database_without_tags_column_is_upgraded(tmp_path):
    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE jobs (role TEXT, job_id TEXT, title TEXT, company TEXT, description TEXT, "
        "link TEXT, saved_at TEXT, PRIMARY KEY (role, job_id))"
    )
    conn.execute(
        "INSERT INTO jobs VALUES ('data analyst', 'old1', 'Data Analyst', 'Acme', 'sql', '', ?)",
        (database.now_text(),),
    )
    conn.commit()
    conn.close()
    saved = database.get_saved_jobs(path, "data analyst")
    assert len(saved) == 1
    assert saved[0]["tags"] == ""


def test_embeddings_are_saved_and_read_back(tmp_path):
    import numpy as np

    path = str(tmp_path / "test.db")
    database.save_embeddings(path, [("a", "h1", [0.5, 0.25]), ("b", "h2", [1.0, 0.0])])
    saved = database.get_embeddings(path, {"a": "h1", "b": "h2", "c": "h3"})
    assert set(saved) == {"a", "b"}
    assert np.allclose(saved["a"], [0.5, 0.25])


def test_embedding_for_changed_text_is_not_returned(tmp_path):
    path = str(tmp_path / "test.db")
    database.save_embeddings(path, [("a", "old", [1.0, 0.0])])
    assert database.get_embeddings(path, {"a": "new"}) == {}
