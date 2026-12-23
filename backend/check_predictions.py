"""End-to-end check of predictions. Usage: python predict_test.py https://your-app"""
import json
import secrets
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def call(path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body else None
    try:
        with urlopen(Request(BASE + path, data, headers), timeout=90) as res:
            return res.status, json.load(res)
    except HTTPError as error:
        return error.code, json.load(error)


code, account = call("/api/auth/signup", {
    "email": f"fan-{secrets.token_hex(4)}@test.com",
    "password": secrets.token_hex(8),
    "name": "Test Fan",
})
print("signup:", code)
token = account["token"]

for _ in range(3):  # the over can move while we are asking
    _, open_over = call("/api/matches/demo/predictions/open")
    guess = {**open_over, "bucket": "6-10"}
    code, reply = call("/api/matches/demo/predictions", guess, token)
    if code == 201:
        break
print("first prediction:", code, "(want 201)")
print("same over again:", call("/api/matches/demo/predictions", guess, token)[0], "(want 409)")

print("waiting for the over to be scored...")
points = 0
for _ in range(45):
    time.sleep(2)
    board = call("/api/matches/demo/leaderboard")[1]["leaderboard"]
    mine = [row for row in board if row["name"] == "Test Fan"]
    points = max((row["points"] for row in mine), default=0)
    if points:
        break
print("points seen:", points, "(10 or 3; 0 means the guess missed)")
print("locked over:", call("/api/matches/demo/predictions", guess, token)[0], "(want 409)")
