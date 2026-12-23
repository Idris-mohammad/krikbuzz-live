"""End-to-end check of fan chat. Usage: python check_chat.py https://your-app"""
import asyncio
import json
import secrets
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from websockets.asyncio.client import connect

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def call(path, body, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(BASE + path, json.dumps(body).encode(), headers)
    try:
        with urlopen(request, timeout=90) as res:
            return res.status, json.load(res)
    except HTTPError as error:
        return error.code, {}


async def main():
    code, account = call("/api/auth/signup", {
        "email": f"chat-{secrets.token_hex(4)}@test.com",
        "password": secrets.token_hex(8),
        "name": "Test Fan",
    })
    print("signup:", code)
    token = account["token"]

    def say(text):
        return call("/api/matches/demo/chat", {"text": text}, token)[0]

    text = f"Great over! {secrets.token_hex(2)}"
    url = BASE.replace("http", "ws", 1) + "/ws?matchId=demo"
    async with connect(url, open_timeout=90) as ws:
        print("clean message:", await asyncio.to_thread(say, text), "(want 201)")
        try:
            async with asyncio.timeout(10):
                while json.loads(await ws.recv()).get("text") != text:
                    pass
            print("received live: True")
        except TimeoutError:
            print("received live: False")

    print("abusive word:", say("you are an idiot"), "(want 422)")
    print("abuse without a bad word (needs AI):",
          say("Nobody likes you, go away and never come back"), "(want 422)")

    time.sleep(11)  # start a fresh 10-second window
    codes = await asyncio.gather(
        *(asyncio.to_thread(say, f"Come on! {i}") for i in range(6)))
    print("six quick messages:", sorted(codes), "(want five 201 and one 429)")


asyncio.run(main())
