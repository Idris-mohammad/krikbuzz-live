from app.rules import RateLimiter, has_bad_word


def test_sixth_message_in_ten_seconds_is_refused():
    limiter = RateLimiter()
    assert all(limiter.allow(1, now=t) for t in range(5))
    assert not limiter.allow(1, now=9.9)
    assert limiter.allow(1, now=10.0)  # the first message has expired


def test_each_user_has_their_own_limit():
    limiter = RateLimiter(limit=1)
    assert limiter.allow(1, now=0)
    assert limiter.allow(2, now=0)


def test_word_list():
    assert has_bad_word("You IDIOT")
    assert not has_bad_word("What a brilliant six!")
    assert not has_bad_word("Scunthorpe shot selection")
