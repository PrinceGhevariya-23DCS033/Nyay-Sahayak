import asyncio

from app.legal_sources.indiacode_ecourts import IndiaCodeEcourtsProvider


def test_section_record_preserves_string_number_and_verified_evidence():
    provider = IndiaCodeEcourtsProvider()
    record = provider._section_record({
        "act": {
            "id": "example-act",
            "short_title": "Example Act",
            "jurisdiction": "Gujarat",
        },
        "section": {
            "number": "43-B",
            "heading": "Deposit",
            "text": "The deposit shall be returned subject to this Act.",
        },
    })
    assert record["section"] == "43-B"
    assert record["act"] == "example-act"
    assert record["source"] == "IndiaCode eCourtsIndia"
    assert record["verified"] is True
    assert record["content"]


def test_search_follows_next_page(monkeypatch):
    provider = IndiaCodeEcourtsProvider()
    calls = []

    async def fake_get(path, params=None):
        calls.append((path, params))
        if len(calls) == 1:
            return {"results": [{"kind": "section", "ref": "act/1"}], "next": "/search?offset=20"}
        return {"results": [{"kind": "act", "ref": "act"}], "next": None}

    monkeypatch.setattr(provider, "_get_json", fake_get)
    results = asyncio.run(provider.search("deposit", limit=20))
    assert len(results) == 2
    assert calls[0][1]["q"] == "deposit"
    assert calls[0][1]["offset"] == 0
    assert calls[1][0] == "/search?offset=20"
    assert calls[1][1] is None


def test_search_failure_does_not_paginate_or_become_no_results(monkeypatch):
    provider = IndiaCodeEcourtsProvider()
    calls = []

    async def fake_get(path, params=None):
        calls.append((path, params))
        provider.last_status = "SOURCE_UNAVAILABLE"
        return None

    monkeypatch.setattr(provider, "_get_json", fake_get)
    results = asyncio.run(provider.search("Consumer Protection Act, 2019"))

    assert results == []
    assert len(calls) == 1
    assert calls[0][1]["offset"] == 0
    assert provider.last_status == "SOURCE_UNAVAILABLE"


def test_search_retries_after_previous_request_error(monkeypatch):
    provider = IndiaCodeEcourtsProvider()
    calls = []

    class Response:
        status_code = 200
        headers = {}

        def json(self):
            return {"results": [{"kind": "section", "ref": "consumer/1"}], "next": None}

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None, headers=None):
            calls.append((url, params))
            if len(calls) == 1:
                raise __import__("httpx").ReadTimeout("timed out")
            return Response()

    monkeypatch.setattr("app.legal_sources.indiacode_ecourts.httpx.AsyncClient", lambda **kwargs: Client())

    assert asyncio.run(provider.search("consumer refund")) == []
    assert asyncio.run(provider.search("consumer refund")) == [{"kind": "section", "ref": "consumer/1"}]
    assert len(calls) == 2
    assert provider.last_status == "SUCCESS"


def test_timeout_retries_same_offset_and_stops_pagination(monkeypatch):
    provider = IndiaCodeEcourtsProvider()
    calls = []

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None, headers=None):
            calls.append((url, params))
            raise __import__("httpx").ReadTimeout("timed out")

    monkeypatch.setattr("app.legal_sources.indiacode_ecourts.httpx.AsyncClient", lambda **kwargs: Client())
    results = asyncio.run(provider.search("consumer refund", limit=10, kind="section"))

    assert results == []
    assert provider.last_status == "INDIACODE_ERROR"
    assert len(calls) == 2
    assert calls[0][1]["offset"] == "0"
    assert calls[1][1]["offset"] == "0"
    assert all(call[1].get("offset") != 20 for call in calls)


def test_etag_cache_reuses_304_payload(monkeypatch):
    provider = IndiaCodeEcourtsProvider()
    calls = []

    class Response:
        status_code = 200
        headers = {"ETag": '"abc"'}

        def json(self):
            return {"ok": True}

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None, headers=None):
            calls.append(headers)
            if len(calls) == 1:
                return Response()
            response = Response()
            response.status_code = 304
            return response

    monkeypatch.setattr("app.legal_sources.indiacode_ecourts.httpx.AsyncClient", lambda **kwargs: Client())
    assert asyncio.run(provider._get_json("/meta")) == {"ok": True}
    assert asyncio.run(provider._get_json("/meta")) == {"ok": True}
    assert calls[1]["If-None-Match"] == '"abc"'


def test_endpoint_methods_are_present():
    provider = IndiaCodeEcourtsProvider()
    for method in (
        "meta", "search", "acts", "act", "section", "instruments", "instrument",
        "judgments", "mappings", "listed_acts", "jurisdictions", "subjects", "repeals",
        "unenforced", "offences", "xrefs", "rates", "tariff", "forms", "cpc_schedule",
        "cpc_order", "cpc_rule",
    ):
        assert hasattr(provider, method)


def test_exact_evidence_rejects_unrelated_state(monkeypatch):
    provider = IndiaCodeEcourtsProvider()

    async def fake_search(query, limit=20, kind=None):
        return [{"kind": "section", "ref": "delhi-act/43-B"}]

    async def fake_section(act_id, number):
        return {"act": {"id": act_id, "jurisdiction": "Delhi"}, "section": {"number": number, "text": "text"}}

    monkeypatch.setattr(provider, "search", fake_search)
    monkeypatch.setattr(provider, "section", fake_section)
    assert asyncio.run(provider.search_evidence("deposit", state="Gujarat")) == []