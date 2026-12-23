from fastapi import APIRouter, Depends, HTTPException, Query

from app import simulator
from app.auth import require_admin
from app.cricket import scorecard
from app.db import pool

router = APIRouter(prefix="/api/matches")


def scoreboard(conn, match):
    latest = conn.execute(
        "select seq, game, innings from balls where match_id = %s "
        "order by seq desc limit 1",
        (match["id"],),
    ).fetchone()
    if not latest:
        return None
    balls = conn.execute(
        "select * from balls where match_id = %s and game = %s order by seq",
        (match["id"], latest["game"]),
    ).fetchall()
    innings = latest["innings"]
    card = scorecard([b for b in balls if b["innings"] == innings])
    card.update(
        last_seq=latest["seq"],
        game=latest["game"],
        innings=innings,
        batting=match["team_a"] if innings == 1 else match["team_b"],
    )
    if innings == 2:
        card["target"] = scorecard([b for b in balls if b["innings"] == 1])["runs"] + 1
    return card


@router.get("")
def list_matches():
    with pool.connection() as conn:
        matches = conn.execute("select * from matches order by id").fetchall()
        for match in matches:
            match["score"] = scoreboard(conn, match)
    return {"matches": matches}


def fetch_balls(match_id, since):
    with pool.connection() as conn:
        rows = conn.execute(
            'select match_id, seq, game, innings, over_no as "over", ball_no as ball, '
            "batter, bowler, runs_batter, extras, extra_type, is_wicket, commentary "
            "from balls where match_id = %s and seq > %s order by seq",
            (match_id, since),
        ).fetchall()
    return [{"type": "ball", **row} for row in rows]


@router.get("/{match_id}/balls")
def get_balls(match_id: str, since: int = Query(0, ge=0)):
    with pool.connection() as conn:
        if not conn.execute("select 1 from matches where id = %s", (match_id,)).fetchone():
            raise HTTPException(404, "Match not found")
    return {"balls": fetch_balls(match_id, since)}


@router.post("/{match_id}/simulate")
async def simulate(match_id: str, admin=Depends(require_admin)):
    if match_id != simulator.MATCH_ID:
        raise HTTPException(404, "Only the demo match can be simulated")
    if not simulator.ENABLED:
        raise HTTPException(409, "Simulator is off on this server")
    simulator.restart.set()
    return {"status": "restarting"}
