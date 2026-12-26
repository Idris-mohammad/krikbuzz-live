import random

from app.cricket import play_match, scorecard
from app.highlights import finished, headline, highlights, innings_done, is_safe_story


def match(seed=1):
    return [{**b, "game": 1} for b in play_match(random.Random(seed))]


def test_both_innings_are_found_when_the_match_ends():
    balls = match()
    assert [g[0]["innings"] for g, _ in finished(balls)] == [1, 2]


def test_unfinished_innings_has_no_summary():
    balls = match()[:30]
    assert finished(balls) == []
    assert not innings_done(balls)


def test_highlights_match_the_balls():
    first = [b for b in match() if b["innings"] == 1]
    lines = highlights(first)
    assert len(lines) == 3
    runs = {}
    for b in first:
        runs[b["batter"]] = runs.get(b["batter"], 0) + b["runs_batter"]
    assert f" {max(runs.values())} run" in lines[0]
    assert f"/{scorecard(first)['wickets']} " in headline(first, ("A", "B"))


def test_unsupported_stories_are_rejected():
    facts = ["Arjun top-scored with 40 runs from 20 balls."]
    assert is_safe_story("Arjun lit up the innings with fearless hitting.", facts)
    assert not is_safe_story("Arjun smashed 99.", facts)
    assert not is_safe_story("Arjun hit fifty.", facts)
    assert not is_safe_story("Arjun led his side to victory.", facts)
    assert not is_safe_story("Kabir was brilliant.", facts)
    assert not is_safe_story("Arjun made the sixth over count.", facts)
