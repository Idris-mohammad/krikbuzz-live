import asyncio
import logging
import os
import time

from app import commentary, summary
from app.highlights import innings_done
from app.cricket import ILLEGAL, play_match, scorecard
from app.db import pool
from app.facts import template_line
from app.hub import hub
from app.predictions import settle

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
            "batter, bowler, runs_batter, extras, extra_type, is_wicket, commentary) "
            "values (%(match_id)s, %(seq)s, %(game)s, %(innings)s, %(over_no)s, "
            "%(ball_no)s, %(batter)s, %(bowler)s, %(runs_batter)s, %(extras)s, "
            "%(extra_type)s, %(is_wicket)s, %(commentary)s)",
            ball,
        )


def live_message(ball, game_balls):
    """What fans receive: the ball plus the score after it."""
    score = scorecard([b for b in game_balls if b["innings"] == ball["innings"]])
    if ball["innings"] == 2:
        first = [b for b in game_balls if b["innings"] == 1]
        score["target"] = scorecard(first)["runs"] + 1
    message = {k: v for k, v in ball.items() if k not in ("over_no", "ball_no")}
    message.update(type="ball", over=ball["over_no"], ball=ball["ball_no"],
                   score=score)
    return message


def finished_over(ball, game_balls):
    """Runs in this over if this ball ended it, otherwise None."""
    innings = [b for b in game_balls if b["innings"] == ball["innings"]]
    over = [b for b in innings if b["over_no"] == ball["over_no"]]
    six_legal = sum(b["extra_type"] not in ILLEGAL for b in over) == 6
    card = scorecard(innings)
    chased = False
    if ball["innings"] == 2:
        first = [b for b in game_balls if b["innings"] == 1]
        chased = card["runs"] > scorecard(first)["runs"]
    innings_done = card["wickets"] == 10 or chased
    if six_legal or innings_done:
        return sum(b["runs_batter"] + b["extras"] for b in over)
    return None


jobs = set()  # keeps background tasks alive until they finish


def in_background(work):
    job = asyncio.create_task(work)
    jobs.add(job)
    job.add_done_callback(jobs.discard)


def request_commentary(balls):
    if hub.rooms.get(MATCH_ID):  # don't spend AI quota when nobody is watching
        in_background(commentary.write(MATCH_ID, balls))


def innings_over(ball, game_balls):
    innings = [b for b in game_balls if b["innings"] == ball["innings"]]
    target = None
    if ball["innings"] == 2:
        first = [b for b in game_balls if b["innings"] == 1]
        target = scorecard(first)["runs"] + 1
    return innings_done(innings, target)


async def run():
    """Plays demo matches forever. Database calls run in threads."""
    while True:
        try:
            seq, game = await asyncio.to_thread(next_numbers)
            await asyncio.to_thread(prune, game)
            restart.clear()
            due = time.monotonic()
            game_balls = []
            waiting = []  # balls still to get AI commentary
            for ball in play_match():
                ball.update(match_id=MATCH_ID, seq=seq, game=game)
                ball["commentary"] = template_line(ball)
                await asyncio.to_thread(save, ball)
                game_balls.append(ball)
                hub.publish(MATCH_ID, live_message(ball, game_balls))
                waiting.append(ball)
                if len(waiting) >= commentary.BATCH:
                    request_commentary(waiting)
                    waiting = []
                runs = finished_over(ball, game_balls)
                if runs is not None:
                    await asyncio.to_thread(
                        settle, MATCH_ID, game, ball["innings"], ball["over_no"], runs
                    )
                    if innings_over(ball, game_balls):
                        in_background(summary.write(MATCH_ID, game, ball["innings"]))
                seq += 1
                due = max(due + INTERVAL, time.monotonic())
                await asyncio.sleep(due - time.monotonic())
                if restart.is_set():
                    break
        except Exception:
            log.exception("Simulator error, starting a new game")
            await asyncio.sleep(INTERVAL)
