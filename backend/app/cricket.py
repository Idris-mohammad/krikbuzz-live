import random

OVERS = 20
ILLEGAL = ("wide", "noball")

TEAMS = [
    ["Arjun", "Kabir", "Rohan", "Vikram", "Sameer", "Irfan",
     "Dev", "Nikhil", "Farhan", "Yash", "Manoj"],
    ["Aditya", "Karan", "Imran", "Rahul", "Suresh", "Ajay",
     "Varun", "Zaid", "Pranav", "Harsh", "Tarun"],
]

OUTCOMES = ["0", "1", "2", "3", "4", "6", "W", "wide", "noball"]
WEIGHTS = [32, 35, 8, 1, 11, 5, 4, 3, 1]


def play_innings(rng, innings, batting, bowling, target=None):
    striker, partner, next_in = batting[0], batting[1], 2
    runs = wickets = 0

    for over_no in range(1, OVERS + 1):
        bowler = bowling[6 + (over_no - 1) % 5]
        legal = 0
        while legal < 6:
            outcome = rng.choices(OUTCOMES, WEIGHTS)[0]
            ball = {
                "innings": innings, "over_no": over_no, "ball_no": legal + 1,
                "batter": striker, "bowler": bowler,
                "runs_batter": 0, "extras": 0,
                "extra_type": None, "is_wicket": False,
            }
            if outcome in ILLEGAL:
                ball["extras"], ball["extra_type"] = 1, outcome
            else:
                legal += 1
                if outcome == "W":
                    ball["is_wicket"] = True
                else:
                    ball["runs_batter"] = int(outcome)

            runs += ball["runs_batter"] + ball["extras"]
            yield ball

            if ball["is_wicket"]:
                wickets += 1
                if wickets == 10:
                    return
                striker, next_in = batting[next_in], next_in + 1
            elif ball["runs_batter"] % 2 == 1:
                striker, partner = partner, striker

            if target and runs >= target:
                return
        striker, partner = partner, striker


def play_match(rng=None):
    rng = rng or random.Random()
    first_total = 0
    for ball in play_innings(rng, 1, TEAMS[0], TEAMS[1]):
        first_total += ball["runs_batter"] + ball["extras"]
        yield ball
    yield from play_innings(rng, 2, TEAMS[1], TEAMS[0], first_total + 1)


def scorecard(balls):
    """Totals for the balls of ONE innings."""
    runs = sum(b["runs_batter"] + b["extras"] for b in balls)
    wickets = sum(b["is_wicket"] for b in balls)
    legal = sum(b["extra_type"] not in ILLEGAL for b in balls)
    return {
        "runs": runs,
        "wickets": wickets,
        "overs": f"{legal // 6}.{legal % 6}",
        "run_rate": round(runs * 6 / legal, 2) if legal else 0.0,
    }


BUCKETS = ["0-5", "6-10", "11+"]


def bucket_for(runs):
    return "0-5" if runs <= 5 else "6-10" if runs <= 10 else "11+"


def points_for(guess, actual):
    """10 for the right bucket, 3 for a neighbouring one."""
    distance = abs(BUCKETS.index(guess) - BUCKETS.index(actual))
    return {0: 10, 1: 3}.get(distance, 0)


def next_over(game, balls, target=None):
    """The (game, innings, over) fans can still predict.

    balls: the current innings so far. target: set in the second innings.
    """
    if not balls:
        return game, 1, 1
    last = balls[-1]
    card = scorecard(balls)
    innings_done = (
        card["wickets"] == 10
        or last["over_no"] == OVERS
        or (target is not None and card["runs"] >= target)
    )
    if not innings_done:
        return game, last["innings"], last["over_no"] + 1
    if last["innings"] == 1:
        return game, 2, 1
    return game + 1, 1, 1
