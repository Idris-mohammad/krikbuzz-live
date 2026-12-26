"""Facts about a finished innings. No database or AI here, so it's easy to test."""
import re

from app.cricket import ILLEGAL, OVERS, TEAMS, scorecard
from app.facts import PLACES, VALUES, batting_totals, wicket_totals


def innings_done(balls, target=None):
    """balls: one innings so far. target: set in the second innings."""
    card = scorecard(balls)
    legal = sum(b["extra_type"] not in ILLEGAL for b in balls)
    return (card["wickets"] == 10 or legal == OVERS * 6
            or (target is not None and card["runs"] >= target))


def plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def highlights(balls):
    """Exactly three facts: best batter, best bowler, biggest over."""
    batting = batting_totals(balls)
    name = max(batting, key=lambda n: (batting[n][0], -batting[n][1]))
    runs, faced = batting[name]
    lines = [f"{name} top-scored with {plural(runs, 'run')} from {plural(faced, 'ball')}."]

    conceded = {}
    overs = {}
    for b in balls:
        total = b["runs_batter"] + b["extras"]
        conceded[b["bowler"]] = conceded.get(b["bowler"], 0) + total
        overs[b["over_no"]] = overs.get(b["over_no"], 0) + total

    wickets = wicket_totals(balls)
    if wickets:
        best = max(wickets, key=lambda n: (wickets[n], -conceded[n]))
        lines.append(f"{best} was the best bowler with {plural(wickets[best], 'wicket')} "
                     f"for {plural(conceded[best], 'run')}.")
    else:
        lines.append("The bowlers did not take a wicket.")

    over = max(overs, key=overs.get)
    lines.append(f"Over {over} was the most expensive, with {plural(overs[over], 'run')}.")
    return lines


def headline(balls, teams, first=None):
    """first: the first innings' balls, when summarising the second."""
    innings = balls[0]["innings"]
    card = scorecard(balls)
    text = (f"{teams[innings - 1]} finished on {card['runs']}/{card['wickets']} "
            f"after {card['overs']} overs.")
    if first is None:
        return text
    before = scorecard(first)["runs"]
    if card["runs"] > before:
        return f"{text} They won with {plural(10 - card['wickets'], 'wicket')} in hand."
    if card["runs"] < before:
        return f"{text} {teams[0]} won by {plural(before - card['runs'], 'run')}."
    return f"{text} The match is tied."


ORDINALS = re.compile(
    r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|"
    r"twelfth|\w+teenth|twentieth|dozen|half.?century|century)\b")


def is_safe_story(story, facts):
    """Rejects a sentence with numbers, results, places or unmentioned players."""
    if not isinstance(story, str) or not 0 < len(story) <= 220:
        return False
    text = story.lower()
    if re.search(r"\d", text) or any(w in VALUES for w in re.findall(r"[a-z]+", text)):
        return False
    if re.search(r"\b(won|wins?|lost|loses?|beat|victory|defeat)\b", text):
        return False
    if PLACES.search(text) or ORDINALS.search(text):
        return False
    said = " ".join(facts)
    return not any(re.search(rf"\b{n}\b", story) and not re.search(rf"\b{n}\b", said)
                   for n in TEAMS[0] + TEAMS[1])


def finished(balls):
    """Splits stored balls (in seq order) into finished innings, oldest first."""
    groups = {}
    for b in balls:
        groups.setdefault((b["game"], b["innings"]), []).append(b)
    result = []
    for (game, innings), group in groups.items():
        first = groups.get((game, 1)) if innings == 2 else None
        target = scorecard(first)["runs"] + 1 if first else None
        if innings_done(group, target):
            result.append((group, first))
    return result
