import random

from app.cricket import play_match
from app.facts import REFUSAL, answer, guess_intent, is_safe_line, template_line

TEAMS = ("Hawks", "Mariners")


def ball(runs=0, wicket=False, batter="Arjun", bowler="Varun", seq=1):
    return {"seq": seq, "innings": 1, "over_no": 1, "batter": batter, "bowler": bowler,
            "runs_batter": runs, "extras": 0, "extra_type": None, "is_wicket": wicket}


def test_every_ball_gets_a_safe_line():
    for b in play_match(random.Random(1)):
        assert is_safe_line(template_line(b), b)


def test_invented_facts_are_rejected():
    assert not is_safe_line("Arjun reaches 50!", ball(4))
    assert not is_safe_line("Kabir watches on.", ball(1))
    assert not is_safe_line("Caught in the deep!", ball(0))
    assert not is_safe_line("Varun slips one down the leg side.", ball(0))
    assert not is_safe_line("Arjun gets off the mark.", ball(1))
    assert not is_safe_line("Another dot ball to Arjun.", ball(0))
    assert is_safe_line("Arjun smashes Varun for four!", ball(4))


def test_answers_come_from_the_balls():
    balls = [ball(4), ball(6), ball(1, batter="Kabir"), ball(wicket=True, batter="Kabir")]
    assert answer("top_scorer", None, balls, TEAMS) == (
        "Top scorer in this match: Arjun with 10 runs.")
    assert answer("score", None, balls, TEAMS) == "Hawks are 11/1 after 0.4 overs."


def test_refuses_what_the_data_cannot_answer():
    for question in ("Who will win?", "How is the weather?", "Who is the captain?"):
        assert answer(guess_intent(question), None, [ball()], TEAMS) == REFUSAL
