from app.services.job_matching import analyze_job_match
def test_job_matching_score(monkeypatch):

    monkeypatch.setattr(
        "app.services.llm_provider.call_groq",
        lambda *args, **kwargs: {
            "score": 78,
            "recommendation": "Strong match",
            "details": ["Python", "FastAPI"]
        }
    )

    result = analyze_job_match(
        cv_text="Python FastAPI backend developer",
        job={
            "title": "Backend Python engineer",
            "skills": ["Python", "FastAPI"],
            "scores": {
                "skillsFit": 0.3,
                "experienceFit": 0.2,
                "projectsFit": 0.2,
                "educationFit": 0.2,
                "communicationFit": 0.1
            }
        }
    )

    assert 0 <= result["score"] <= 1
    assert result["recommendation"] == "hire"
