from app.legal_sources.supreme_court import SupremeCourtProvider


def test_supreme_court_404_is_marked_unavailable_without_retry(monkeypatch):
    calls = []

    class Response:
        status_code = 404
        text = "not found"

    def fake_get(*args, **kwargs):
        calls.append((args, kwargs))
        return Response()

    import app.legal_sources.supreme_court as supreme_module
    monkeypatch.setattr(supreme_module.httpx, "get", fake_get)
    provider = SupremeCourtProvider()

    assert provider.search_judgments("consumer dispute") == []
    assert provider.search_judgments("consumer dispute") == []
    assert len(calls) == 1
    assert provider.last_status == "SOURCE_UNAVAILABLE"
    assert provider.unavailable is True
