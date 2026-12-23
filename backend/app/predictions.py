from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field

from app.auth import current_user
from app.cricket import BUCKETS, bucket_for, next_over, points_for, scorecard
from app.db import pool

router = APIRouter(prefix="/api/matches")


class Prediction(BaseModel):
    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=1, le=20)
    bucket: Literal["0-5", "6-10", "11+"]


def open_over(conn, match_id):
    if not conn.execute("select 1 from matches where id = %s", (match_id,)).fetchone():
        raise HTTPException(404, "Match not found")
    latest = conn.execute(
        "select game, innings from balls where match_id = %s order by seq desc limit 1",
        (match_id,),
    ).fetchone()
    if not latest:
        return 1, 1, 1
    balls = conn.execute(
        "select * from balls where match_id = %s and game = %s order by seq",
        (match_id, latest["game"]),
    ).fetchall()
    current = [b for b in balls if b["innings"] == latest["innings"]]
    target = None
    if latest["innings"] == 2:
        target = scorecard([b for b in balls if b["innings"] == 1])["runs"] + 1
    return next_over(latest["game"], current, target)


@router.get("/{match_id}/predictions/open")
def get_open_over(match_id: str):
    with pool.connection() as conn:
        _, innings, over = open_over(conn, match_id)
    return {"innings": innings, "over": over}


@router.post("/{match_id}/predictions", status_code=201)
def predict(match_id: str, body: Prediction, user=Depends(current_user)):
    try:
        with pool.connection() as conn:
            game, innings, over = open_over(conn, match_id)
            if (body.innings, body.over) != (innings, over):
                raise HTTPException(
                    409, f"Locked. Open now: innings {innings}, over {over}"
                )
            # The "not exists" check locks the over if its first ball just arrived.
            row = conn.execute(
                "insert into predictions "
                "(user_id, match_id, game, innings, over_no, bucket) "
                "select %(user)s, %(match)s, %(game)s, %(innings)s, %(over)s, %(bucket)s "
                "where not exists (select 1 from balls where match_id = %(match)s "
                "and game = %(game)s and innings = %(innings)s and over_no = %(over)s) "
                "returning id",
                {"user": user["id"], "match": match_id, "game": game,
                 "innings": innings, "over": over, "bucket": body.bucket},
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, "You already predicted this over")
    if not row:
        raise HTTPException(409, "Locked. That over has started")
    return {"id": row["id"], "innings": innings, "over": over, "bucket": body.bucket}


@router.get("/{match_id}/leaderboard")
def leaderboard(match_id: str):
    with pool.connection() as conn:
        rows = conn.execute(
            "select u.name, coalesce(sum(p.points), 0)::int as points, "
            "count(*)::int as predictions "
            "from predictions p join users u on u.id = p.user_id "
            "where p.match_id = %s group by u.id, u.name "
            "order by points desc, predictions, u.id limit 20",
            (match_id,),
        ).fetchall()
    return {"leaderboard": [{"rank": i, **row} for i, row in enumerate(rows, 1)]}


def settle(match_id, game, innings, over, runs):
    """Scores every prediction for an over that has just finished."""
    actual = bucket_for(runs)
    with pool.connection() as conn:
        for guess in BUCKETS:
            conn.execute(
                "update predictions set points = %s where match_id = %s and game = %s "
                "and innings = %s and over_no = %s and bucket = %s and points is null",
                (points_for(guess, actual), match_id, game, innings, over, guess),
            )
