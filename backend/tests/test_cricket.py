import random

from app.cricket import ILLEGAL, play_match, scorecard


def ball(runs=0, extras=0, extra_type=None, wicket=False):
    return {"runs_batter": runs, "extras": extras,
            "extra_type": extra_type, "is_wicket": wicket}


def test_wides_add_runs_but_not_balls():
    card = scorecard([ball(4), ball(extras=1, extra_type="wide")])
    assert card == {"runs": 5, "wickets": 0, "overs": "0.1", "run_rate": 30.0}


def test_six_legal_balls_make_an_over():
    assert scorecard([ball(1)] * 6)["overs"] == "1.0"


def test_empty_innings():
    assert scorecard([])["run_rate"] == 0.0


def test_match_rules_hold_for_many_games():
    for seed in range(500):
        balls = list(play_match(random.Random(seed)))
        first, second = ([b for b in balls if b["innings"] == n] for n in (1, 2))
        for innings in (first, second):
            assert scorecard(innings)["wickets"] <= 10
            for over in range(1, 21):
                legal = [b for b in innings
                         if b["over_no"] == over and b["extra_type"] not in ILLEGAL]
                assert len(legal) <= 6
        target = scorecard(first)["runs"] + 1
        assert scorecard(second[:-1])["runs"] < target