from app.storage.jobs_store import JOBS


def test_jobs_store_insert():
    JOBS.clear()

    JOBS["job1"] = {
        "title": "Backend Developer",
        "skills": ["Python", "FastAPI"]
    }

    assert "job1" in JOBS
    assert JOBS["job1"]["title"] == "Backend Developer"
