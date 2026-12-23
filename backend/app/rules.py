"""Chat rules that need no database or network."""
import re
import time
from collections import deque

# A safety net for obvious abuse. The AI handles the subtler cases.
BAD_WORDS = re.compile(
    r"\b(f+u+c+k\w*|shit\w*|bitch\w*|bastard\w*|assholes?|idiots?|morons?|"
    r"chutiya\w*|madarchod|bhosdike|behenchod|kill\s+yourself)\b",
    re.IGNORECASE,
)


def has_bad_word(text):
    return bool(BAD_WORDS.search(text))


class RateLimiter:
    """At most `limit` messages per user in any `window` seconds."""

    def __init__(self, limit=5, window=10.0):
        self.limit, self.window = limit, window
        self.sent = {}  # user id -> times of recent messages

    def allow(self, user_id, now=None):
        now = time.monotonic() if now is None else now
        times = self.sent.setdefault(user_id, deque())
        while times and now - times[0] >= self.window:
            times.popleft()
        if len(times) >= self.limit:
            return False
        times.append(now)
        return True
