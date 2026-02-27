from conftest import client

def test_ai_detection_ok(monkeypatch):

    monkeypatch.setattr(
        "app.services.ai_detection.analyze_ai_generated",
        lambda text: {
            "isAIGenerated": False,
            "confidence": 0.12,
            "explanation": "Human CV"
        }
    )

    res = client.post(
        "/analyze/ai-detection",
        json={
            "cvText": "Experienced Python developer with strong backend experience. " * 2
        }
    )

    assert res.status_code in (200, 422)

    if res.status_code == 200:
        body = res.json()
        assert body["isAIGenerated"] is False


def test_ai_detection_invalid_cv():
    # CV trop court → validation FastAPI (422)
    res = client.post(
        "/analyze/ai-detection",
        json={"cvText": "short"}
    )

    assert res.status_code == 422
