import json
from datetime import date

import httpx
import pytest

from app import ai

from .test_stickers import team  # noqa: F401 - fixture

SEEN = []


def fake_transport(answer):
    def handler(request: httpx.Request) -> httpx.Response:
        SEEN.append((str(request.url), request.headers.get("authorization"), json.loads(request.content)))
        if answer is None:
            return httpx.Response(401, json={"error": {"message": "bad key"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})
    return httpx.MockTransport(handler)


@pytest.fixture
def model(monkeypatch):
    box = {"answer": "OK"}
    real = httpx.AsyncClient

    def client(*a, **kw):
        kw["transport"] = fake_transport(box["answer"])
        return real(*a, **kw)
    monkeypatch.setattr(ai.httpx, "AsyncClient", client)
    return box


def test_endpoint():
    assert ai.endpoint("http://ollama:11434") == "http://ollama:11434/v1/chat/completions"
    assert ai.endpoint("https://api.example.com/v1/") == "https://api.example.com/v1/chat/completions"


async def test_ai_helper(client, team, model):
    ivan_id, ivan = team["ivan"]
    assert (await ivan.post("/api/ai/suggest", json={"title": "x"})).json()["detail"] == "ai.off"
    assert (await client.get("/api/auth/me")).json()["ai"] is False
    model["answer"] = None
    r = await client.put("/api/admin/ai", json={"url": "http://ollama:11434", "model": "qwen", "api_key": "k1"})
    assert r.status_code == 422 and r.json()["detail"] == "ai.failed:401: bad key"
    model["answer"] = "OK"
    r = await client.put("/api/admin/ai", json={"url": "http://ollama:11434", "model": "qwen", "api_key": "k1"})
    assert r.json() == {"enabled": True, "url": "http://ollama:11434", "model": "qwen", "has_key": True}
    assert SEEN[-1][0] == "http://ollama:11434/v1/chat/completions" and SEEN[-1][1] == "Bearer k1"
    assert (await ivan.get("/api/auth/me")).json()["ai"] is True

    model["answer"] = '<think>hmm</think>Sure: {"quadrant": "do", "deadline": "2026-12-18", "reason": "Server is down"}'
    r = await ivan.post("/api/ai/suggest", json={"title": "Server down", "body": "fix by Friday", "today": "2026-12-14"})
    assert r.json() == {"quadrant": "do", "deadline": "2026-12-18", "reason": "Server is down"}
    model["answer"] = '{"quadrant": "plan", "deadline": "1999-01-01", "reason": ""}'
    assert (await ivan.post("/api/ai/suggest", json={"title": "x", "today": "2026-12-14"})).json()["deadline"] is None
    model["answer"] = "no idea"
    assert (await ivan.post("/api/ai/suggest", json={"title": "x"})).status_code == 502

    s = (await ivan.post("/api/stickers", json={"title": "Order paper", "body": "A4"})).json()
    assert (await ivan.post(f"/api/ai/summary/{s['id']}")).json()["detail"] == "ai.nothing"
    await ivan.post(f"/api/stickers/{s['id']}/actions", json={"action": "comment", "text": "Ordered 10 boxes"})
    model["answer"] = "Paper is ordered."
    assert (await ivan.post(f"/api/ai/summary/{s['id']}")).json() == {"text": "Paper is ordered."}
    petr_id, petr = team["petr"]
    assert (await petr.post(f"/api/ai/summary/{s['id']}")).status_code in (403, 404)
    assert (await client.delete("/api/admin/ai")).status_code == 204
    assert (await ivan.get("/api/auth/me")).json()["ai"] is False
    _ = date
