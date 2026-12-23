import os

import httpx
from dotenv import load_dotenv

load_dotenv(".env", encoding="utf-8-sig")

BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
MODEL = "gemini-3.1-flash-lite"
headers = {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"}

res = httpx.post(
    f"{BASE}/chat/completions",
    headers=headers,
    json={
        "model": MODEL,
        "messages": [{"role": "user", "content": "Reply with one word: ready"}],
        "reasoning_effort": "low",
    },
    timeout=30,
)
print(res.status_code)
print(res.json()["choices"][0]["message"]["content"] if res.is_success else res.text)

models = httpx.get(f"{BASE}/models", headers=headers, timeout=30)
if models.is_success:
    print([m["id"] for m in models.json()["data"] if "flash-lite" in m["id"]])