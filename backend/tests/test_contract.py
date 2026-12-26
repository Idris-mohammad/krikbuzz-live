"""Checks the required API contract against the real database.

Needs DATABASE_URL and JWT_SECRET (backend/.env). Accounts it creates are
deleted afterwards. The AI is switched off so results don't depend on it.
"""
import os
import secrets
from pathlib import Path

import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env", encoding="utf-8-sig")
if not os.getenv("DATABASE_URL") or not os.getenv("JWT_SECRET"):
    pytest.skip("needs DATABASE_URL and JWT_SECRET", allow_module_level=True)
os.environ["LLM_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.db import pool  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
PREFIX = f"contract-{secrets.token_hex(4)}"
MATCH = "/api/matches/demo"


def signup(tag):
    body = {"email": f"{PREFIX}-{tag}@example.com", "password": "secret123", "name": "Contract Test"}
    res = client.post("/api/auth/signup", json=body)
    assert res.status_code in (200, 201), res.text
    return body, res.json()


def bearer(data):
    return {"Authorization": f"Bearer {data['token']}"}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    ids = "(select id from users where email like %s)"
    with pool.connection() as conn:
        for sql in (f"delete from predictions where user_id in {ids}",
                    f"delete from chat_messages where user_id in {ids}",
                    "delete from users where email like %s"):
            conn.execute(sql, (PREFIX + "%",))


@pytest.fixture(scope="module")
def fan():
    return signup("fan")[1]


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_signup_and_login():
    body, data = signup("login")
    assert data["token"] and data["user"]["role"] == "fan"
    res = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    assert res.status_code == 200 and res.json()["token"]
    wrong = client.post("/api/auth/login", json={"email": body["email"], "password": "not-this-one"})
    assert wrong.status_code == 401
    assert client.post("/api/auth/signup", json=body).status_code == 409


def test_login_is_required_and_fans_are_not_admins(fan):
    assert client.post(f"{MATCH}/chat", json={"text": "hi"}).status_code == 401
    assert client.post(f"{MATCH}/simulate", headers=bearer(fan)).status_code == 403


def test_matches_and_balls():
    assert any(m["id"] == "demo" for m in client.get("/api/matches").json()["matches"])
    balls = client.get(f"{MATCH}/balls?since=0").json()["balls"]
    seqs = [b["seq"] for b in balls]
    assert seqs == sorted(set(seqs))
    assert all(b["type"] == "ball" for b in balls)


def test_websocket_replays_missed_balls_in_order():
    seqs = [b["seq"] for b in client.get(f"{MATCH}/balls?since=0").json()["balls"]]
    if len(seqs) < 6:
        pytest.skip("not enough stored balls yet")
    since = seqs[-6]
    with client.websocket_connect(f"/ws?matchId=demo&since={since}") as ws:
        got = [ws.receive_json() for _ in range(5)]
    assert [m["type"] for m in got] == ["ball"] * 5
    assert [m["seq"] for m in got] == list(range(since + 1, since + 6))


def test_one_prediction_per_over(fan):
    for _ in range(3):  # the over can start between the two calls on a live match
        over = client.get(f"{MATCH}/predictions/open").json()
        body = {**over, "bucket": "6-10"}
        res = client.post(f"{MATCH}/predictions", json=body, headers=bearer(fan))
        if res.status_code == 201:
            break
    assert res.status_code == 201, res.text
    again = client.post(f"{MATCH}/predictions", json=body, headers=bearer(fan))
    assert again.status_code == 409
    assert "leaderboard" in client.get(f"{MATCH}/leaderboard").json()


def test_chat_moderation_and_rate_limit():
    user = bearer(signup("chat")[1])

    def send(text):
        return client.post(f"{MATCH}/chat", json={"text": text}, headers=user).status_code

    assert send("you idiot") == 422
    assert [send("Go team!") for _ in range(4)] == [201] * 4
    assert send("Go team!") == 429


def test_ask_refuses_what_the_data_cannot_answer(fan):
    res = client.post(f"{MATCH}/ask", json={"question": "What is the weather like?"}, headers=bearer(fan))
    assert res.status_code == 200
    assert "can't answer" in res.json()["answer"]
