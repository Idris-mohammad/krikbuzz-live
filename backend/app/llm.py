"""One small door to the AI. Returns None when the AI can't be reached."""
import logging
import os
import time

import httpx

BASE_URL = os.getenv(
    "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"
)
MODELS = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]  # separate quotas

log = logging.getLogger("uvicorn.error")
resting = {}  # model -> time when we may try it again


async def ask_llm(system, user, timeout=4.0):
    key = os.getenv("LLM_API_KEY")
    if not key:
        return None
    async with httpx.AsyncClient(timeout=timeout) as client:
        for model in MODELS:
            if time.monotonic() < resting.get(model, 0):
                continue
            try:
                res = await client.post(
                    f"{BASE_URL}/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": model,
                        "reasoning_effort": "low",
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                    },
                )
                res.raise_for_status()
                return res.json()["choices"][0]["message"]["content"].strip()
            except Exception as error:
                log.warning("AI call to %s failed: %s", model, type(error).__name__)
                resting[model] = time.monotonic() + 30
    return None
