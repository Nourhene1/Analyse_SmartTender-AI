from app.services.groq_service import call_groq


class MockResponse:
    status_code = 200
    headers = {}

    def raise_for_status(self):
        pass

    def json(self):
        return {
            "choices": [{
                "message": {
                    "content": '{"ok": true}'
                }
            }]
        }


def test_groq_call_mock(monkeypatch):

    monkeypatch.setattr(
        "requests.post",
        lambda *a, **k: MockResponse()
    )

    res = call_groq(
        messages=[{"role": "user", "content": "test"}]
    )

    assert isinstance(res, dict)
