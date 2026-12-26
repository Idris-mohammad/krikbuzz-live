"""AI commentary, written in the background so balls are never delayed."""
import asyncio
import json
import logging
import re
import time

from app.db import pool
from app.facts import is_safe_line
from app.hub import hub
from app.llm import ask_llm

BATCH = 4          # one AI call covers this many balls
DAILY_CALLS = 700  # leaves the rest of the free quota for chat and questions

PROMPT = (
    "You are a cricket commentator. For each ball in the JSON list write one short, "
    "lively line of at most 15 words. Use only that ball's data, as if you saw no other ball. Never mention "
    "scores, totals, overs, other players, delivery types, field positions, shot "
    "directions or anything not given. "
    'Reply with JSON only: {"<seq>": "<line>"}.'
)

log = logging.getLogger("uvicorn.error")
used = {"day": "", "calls": 0}


def within_budget():
    today = time.strftime("%Y-%m-%d")
    if used["day"] != today:
        used.update(day=today, calls=0)
    used["calls"] += 1
    return used["calls"] <= DAILY_CALLS


def parse(reply):
    try:
        found = json.loads(re.search(r"\{.*\}", reply, re.DOTALL).group())
        return found if isinstance(found, dict) else {}
    except (AttributeError, TypeError, ValueError):
        return {}


def store(match_id, seq, line):
    with pool.connection() as conn:
        conn.execute(
            "update balls set commentary = %s where match_id = %s and seq = %s",
            (line, match_id, seq),
        )


async def write(match_id, balls):
    try:
        if not within_budget():
            return
        data = [{
            "seq": b["seq"], "batter": b["batter"], "bowler": b["bowler"],
            "runs_off_bat": b["runs_batter"], "extra": b["extra_type"],
            "wicket": b["is_wicket"],
        } for b in balls]
        lines = parse(await ask_llm(PROMPT, json.dumps(data), timeout=8))
        for ball in balls:
            line = lines.get(str(ball["seq"]))
            if not is_safe_line(line, ball):
                continue  # keep the rule-based line
            await asyncio.to_thread(store, match_id, ball["seq"], line)
            # "ball_seq", not "seq": this is not a new ball.
            hub.publish(match_id, {"type": "commentary", "ball_seq": ball["seq"],
                                   "commentary": line})
    except Exception:
        log.exception("Commentary failed")
