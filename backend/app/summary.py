"""Innings summaries. Python works out every fact; the AI only adds one sentence."""
import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException

from app.commentary import within_budget
from app.db import pool
from app.highlights import finished, headline, highlights, is_safe_story
from app.hub import hub
from app.llm import ask_llm

router = APIRouter(prefix="/api/matches")
log = logging.getLogger("uvicorn.error")
stories = {}  # (match_id, game, innings) -> AI sentence

PROMPT = (
    "You are a cricket writer. From the JSON facts about one innings, write one lively "
    "sentence of at most 25 words. Do not use any numbers, do not say who won or lost, "
    "and do not add anything that is not in the facts. Reply with the sentence only."
)


def build(match_id, group, first, teams):
    game, innings = group[0]["game"], group[0]["innings"]
    return {
        "game": game,
        "innings": innings,
        "team": teams[innings - 1],
        "headline": headline(group, teams, first),
        "highlights": highlights(group),
        "story": stories.get((match_id, game, innings)),
    }


def load(match_id):
    with pool.connection() as conn:
        match = conn.execute("select * from matches where id = %s", (match_id,)).fetchone()
        if not match:
            raise HTTPException(404, "Match not found")
        # The last two games, so a result stays visible after the next game starts.
        balls = conn.execute(
            "select * from balls where match_id = %s and game >= "
            "(select max(game) - 1 from balls where match_id = %s) order by seq",
            (match_id, match_id),
        ).fetchall()
    return balls, (match["team_a"], match["team_b"])


@router.get("/{match_id}/summary")
def summaries(match_id: str):
    balls, teams = load(match_id)
    latest = finished(balls)[-2:]
    return {"summaries": [build(match_id, g, f, teams) for g, f in reversed(latest)]}


async def write(match_id, game, innings):
    """Runs in the background when an innings ends."""
    try:
        hub.publish(match_id, {"type": "summary"})  # the facts are ready now
        if not hub.rooms.get(match_id) or not within_budget():
            return
        balls, teams = await asyncio.to_thread(load, match_id)
        for group, first in finished(balls):
            if (group[0]["game"], group[0]["innings"]) != (game, innings):
                continue
            # Only the batter and bowler: the AI once read the expensive over
            # backwards, so it is no longer told about it.
            facts = highlights(group)[:2]
            data = {"team": teams[innings - 1], "facts": facts}
            story = await ask_llm(PROMPT, json.dumps(data), timeout=8)
            if is_safe_story(story, facts):
                stories[(match_id, game, innings)] = story
                for key in list(stories)[:-10]:  # keep memory small
                    del stories[key]
                hub.publish(match_id, {"type": "summary"})
    except Exception:
        log.exception("Summary failed")
