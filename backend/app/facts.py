"""Commentary lines and match answers, built only from stored balls."""
import random
import re

from app.cricket import ILLEGAL, TEAMS, scorecard

LINES = {
    "W": ["{bowler} strikes! {batter} has to go.", "Big moment, {bowler} gets rid of {batter}."],
    "6": ["{batter} launches {bowler} for six!", "That is huge from {batter}, six off {bowler}."],
    "4": ["{batter} finds the boundary off {bowler}.", "Four! {batter} times it beautifully."],
    "0": ["Dot ball, {bowler} keeps {batter} quiet.", "No run, tidy from {bowler}."],
    "run": ["{batter} works {bowler} away for {runs}.", "{runs} more to {batter}."],
    "wide": ["Wide from {bowler}, an extra run.", "{bowler} strays wide."],
    "noball": ["No-ball from {bowler}, an extra run.", "{bowler} oversteps: no-ball."],
}


def template_line(ball):
    if ball["is_wicket"]:
        key = "W"
    elif ball["extra_type"]:
        key = ball["extra_type"]
    else:
        key = str(ball["runs_batter"]) if ball["runs_batter"] in (0, 4, 6) else "run"
    return random.choice(LINES[key]).format(runs=ball["runs_batter"], **{
        "batter": ball["batter"], "bowler": ball["bowler"]})


WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
         "nine", "ten", "twenty", "thirty", "forty", "fifty", "hundred"]
VALUES = dict(zip(WORDS, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 30, 40, 50, 100]))


PLACES = re.compile(
    r"\b(leg.?side|off.?side|mid.?wicket|covers?|long.?on|long.?off|square|third man|"
    r"fine leg|point|gully|stumps|yorker|bouncer|full.?toss|deep|boundary rope)\b")


HISTORY = re.compile(
    r"\b(again|another|off the mark|back.to.back|consecutive|in a row|first|finally|"
    r"still|continues?|remains?|once more|maiden|hat.?trick|century|milestone|"
    r"beats the bat|edges?)\b")


def is_safe_line(line, ball):
    """Rejects AI lines that mention anything the ball data doesn't support."""
    if not isinstance(line, str) or not 0 < len(line) <= 160:
        return False
    text = line.lower()
    allowed = {ball["runs_batter"] + ball["extras"]}
    numbers = [int(n) for n in re.findall(r"\d+", text)]
    numbers += [VALUES[w] for w in re.findall(r"[a-z]+", text) if w in VALUES]
    if any(n not in allowed for n in numbers):
        return False
    for name in TEAMS[0] + TEAMS[1]:
        if name not in (ball["batter"], ball["bowler"]) and re.search(rf"\b{name}\b", line):
            return False
    if not ball["is_wicket"] and re.search(
            r"\b(wicket|bowled him|caught|lbw|stumped|dismissed)\b", text):
        return False
    if ball["runs_batter"] < 4 and re.search(r"\b(boundary|maximum)\b", text):
        return False
    # The data says nothing about where, how, or what happened before this ball.
    if PLACES.search(text) or HISTORY.search(text):
        return False
    return True


REFUSAL = "I can only answer from this match's scoring data, so I can't answer that."
INTENTS = ["score", "top_scorer", "top_wicket_taker", "player_runs", "player_wickets",
           "run_rate", "target", "fours", "sixes", "extras", "last_wicket", "unknown"]


def find_player(question):
    for name in TEAMS[0] + TEAMS[1]:
        if re.search(rf"\b{name}\b", question, re.IGNORECASE):
            return name
    return None


def guess_intent(question):
    """Used when the AI is unavailable. Anything unclear is 'unknown'."""
    q = question.lower()
    if re.search(r"\b(will|would|predict|why|weather|toss|captain|stadium|venue|yesterday|last match)\b", q):
        return "unknown"
    player = find_player(question)
    rules = [
        (r"top scorer|most runs|highest scorer", "top_scorer"),
        (r"most wickets|top bowler|best bowler|wicket.?taker", "top_wicket_taker"),
        (r"last wicket|who (got|was) out", "last_wicket"),
        (r"target|need|chase", "target"),
        (r"run.?rate", "run_rate"),
        (r"\bfours?\b", "fours"),
        (r"\bsix(es)?\b", "sixes"),
        (r"\bextras?\b|wides?|no.?balls?", "extras"),
    ]
    for pattern, intent in rules:
        if re.search(pattern, q):
            return intent
    if player and "wicket" in q:
        return "player_wickets"
    if player and re.search(r"runs?|scored?", q):
        return "player_runs"
    if re.search(r"score|how many runs", q):
        return "score"
    return "unknown"


def batting_totals(balls):
    totals = {}
    for b in balls:
        row = totals.setdefault(b["batter"], [0, 0])
        row[0] += b["runs_batter"]
        row[1] += b["extra_type"] != "wide"
    return totals


def wicket_totals(balls):
    totals = {}
    for b in balls:
        if b["is_wicket"]:
            totals[b["bowler"]] = totals.get(b["bowler"], 0) + 1
    return totals


def leaders(values):
    best = max(values.values())
    return " and ".join(n for n, v in values.items() if v == best), best


def answer(intent, player, balls, teams):
    """balls: every ball of the current game. All numbers are computed here."""
    if intent not in INTENTS or intent == "unknown" or not balls:
        return REFUSAL
    innings = balls[-1]["innings"]
    current = [b for b in balls if b["innings"] == innings]
    card = scorecard(current)
    team = teams[innings - 1]

    if intent == "score":
        return f"{team} are {card['runs']}/{card['wickets']} after {card['overs']} overs."
    if intent == "run_rate":
        return f"{team}'s run rate is {card['run_rate']}."
    if intent == "target":
        if innings == 1:
            return f"There is no target yet: {team} are batting first."
        target = scorecard([b for b in balls if b["innings"] == 1])["runs"] + 1
        need = max(target - card["runs"], 0)
        return f"{team}'s target is {target}. They need {need} more runs."
    if intent == "top_scorer":
        names, runs = leaders({n: t[0] for n, t in batting_totals(balls).items()})
        return f"Top scorer in this match: {names} with {runs} runs."
    if intent == "top_wicket_taker":
        wickets = wicket_totals(balls)
        if not wickets:
            return "No wickets have fallen yet."
        names, count = leaders(wickets)
        return f"Most wickets in this match: {names} with {count}."
    if intent == "player_runs":
        if player not in batting_totals(balls):
            return f"{player} has not batted in this match yet." if player else REFUSAL
        runs, faced = batting_totals(balls)[player]
        return f"{player} has {runs} runs from {faced} balls."
    if intent == "player_wickets":
        if not player:
            return REFUSAL
        return f"{player} has taken {wicket_totals(balls).get(player, 0)} wickets in this match."
    if intent in ("fours", "sixes"):
        value = 4 if intent == "fours" else 6
        hits = [b for b in balls if b["runs_batter"] == value
                and (not player or b["batter"] == player)]
        return f"{player or 'Both teams together'} hit {len(hits)} {intent} in this match."
    if intent == "extras":
        total = sum(b["extras"] for b in balls if b["extra_type"] in ILLEGAL)
        return f"There have been {total} extras from wides and no-balls in this match."
    if intent == "last_wicket":
        fallen = [b for b in balls if b["is_wicket"]]
        if not fallen:
            return "No wickets have fallen yet."
        b = fallen[-1]
        return (f"The last wicket was {b['batter']}, taken by {b['bowler']} "
                f"in over {b['over_no']} of innings {b['innings']}.")
    return REFUSAL
