from app.services.llm_provider import call_llm_with_fallback

def test_llm_provider(monkeypatch):

    monkeypatch.setattr(
        "app.services.llm_provider.call_groq",
        lambda *args, **kwargs: {
            "isAIGenerated": True,
            "confidence": 0.9,
            "explanation": "AI CV"
        }
    )

    result = call_llm_with_fallback([
        {"role": "system", "content": "system"},
        {"role": "user", "content": "user"}
    ])

    assert result["confidence"] == 0.9
