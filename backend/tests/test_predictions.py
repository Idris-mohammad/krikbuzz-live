from app.cricket import bucket_for, next_over, points_for


def balls(innings, over, runs=1, wickets=0):
    return [{"innings": innings, "over_no": over, "runs_batter": runs, "extras": 0,
             "extra_type": None, "is_wicket": i < wickets} for i in range(max(1, wickets))]


def test_bucket_edges():
    assert [bucket_for(r) for r in (0, 5, 6, 10, 11)] == [
        "0-5", "0-5", "6-10", "6-10", "11+"]


def test_points():
    assert points_for("6-10", "6-10") == 10
    assert points_for("0-5", "6-10") == 3
    assert points_for("0-5", "11+") == 0


def test_next_over_is_the_one_not_started():
    assert next_over(1, []) == (1, 1, 1)
    assert next_over(1, balls(1, 4)) == (1, 1, 5)


def test_next_over_moves_past_a_finished_innings():
    assert next_over(1, balls(1, 20)) == (1, 2, 1)
    assert next_over(1, balls(1, 7, wickets=10)) == (1, 2, 1)
    assert next_over(1, balls(2, 9, runs=50), target=40) == (2, 1, 1)
