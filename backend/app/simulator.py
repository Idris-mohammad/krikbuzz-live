import asyncio
import logging
import os
import time

from app.cricket import play_match
from app.db import pool

MATCH_ID = "demo"
INTERVAL = 2.5    # seconds between balls (the brief allows up to 3)
KEEP_GAMES = 5    # older games are deleted to save space
ENABLED = os.getenv("SIMULATOR") == "1"

log = logging.getLogger("uvicorn.error")
restart = asyncio.Event()


def next_numbers():
    with pool.connection() as conn:
        row = conn.execute(
            "select coalesce(max(seq), 0) as seq, coalesce(max(game), 0) as game "
            "from balls where match_id = %s",
            (MATCH_ID,),
        ).fetchone()
    return row["seq"] + 1, row["game"] + 1


def prune(game):
    with pool.connection() as conn:
        conn.execute(
            "delete from balls where match_id = %s and game <= %s",
            (MATCH_ID, game - KEEP_GAMES),
        )


def save(ball):
    with pool.connection() as conn:
        conn.execute(
            "insert into balls (match_id, seq, game, innings, over_no, ball_no, "
            "batter, bowler, runs_batter, extras, extra_type, is_wicket) "
            "values (%(match_id)s, %(seq)s, %(game)s, %(innings)s, %(over_no)s, "
            "%(ball_no)s, %(batter)s, %(bowler)s, %(runs_batter)s, %(extras)s, "
            "%(extra_type)s, %(is_wicket)s)",
            ball,
        )


async def run():
    """Plays demo matches forever. Database calls run in threads."""
    while True:
        try:
            seq, game = await asyncio.to_thread(next_numbers)
            await asyncio.to_thread(prune, game)
            restart.clear()
            due = time.monotonic()
            for ball in play_match():
                ball.update(match_id=MATCH_ID, seq=seq, game=game)
                await asyncio.to_thread(save, ball)
                seq += 1
                due = max(due + INTERVAL, time.monotonic())
                await asyncio.sleep(due - time.monotonic())
                if restart.is_set():
                    break
        except Exception:
            log.exception("Simulator error, starting a new game")
            await asyncio.sleep(INTERVAL)