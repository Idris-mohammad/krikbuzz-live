# Krikbuzz Live

A real-time cricket match centre with AI: live ball-by-ball feed, over predictions with a leaderboard, moderated fan chat and "Ask the match". A simulator plays the demo match (`demo`) around the clock.

**Live:** https://krikbuzz-live-vt2t.onrender.com (free hosting: the first request after a quiet spell can take up to a minute)

## Test logins

| Role | Email | Password |
|---|---|---|
| Fan | fan@example.com | KrikFan#2026 |
| Admin | admin@example.com | KrikAdmin#2026 |

These are public demo accounts. The admin can only restart the demo match.

## Features

| Requirement | Status |
|---|---|
| M1 Sign up, log in, fan and admin roles checked on the server | Done |
| M2 Every delivery stored with a sequence number; score, overs, run rate | Done |
| M3 WebSocket fan-out and ordered replay on reconnect | Done |
| M4 Next-over predictions, locking, scoring, leaderboard | Done |
| M5 Chat with rate limit (5 per 10 s) and AI moderation | Done |
| M6 AI commentary and "Ask the match" | Done |
| M7 Mobile-first UI, loading/empty/error states, keyboard and screen reader basics | Done |
| G1 Two instances with Redis pub/sub | Not done |
| G2 AI innings summary with 3 highlights | Done |
| Bonus: offline scorecard (PWA), voice Ask | Done |
| Bonus: push notifications | Not done |

## Run it locally

Needs Python 3.11+ and a PostgreSQL database.

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
cd backend
pip install -r requirements.txt
copy .env.example .env             # then fill in the values
python init_db.py                  # creates tables and the demo match
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Set `SIMULATOR=1` to play the match, on **one** server per database only.

## Tests

```bash
cd backend
python -m pytest -q                                   # unit and API contract tests
python loadtest.py wss://krikbuzz-live-vt2t.onrender.com   # 50 WebSocket clients
```

Contract tests use the database in `.env` and delete the accounts they create. Without `.env` they are skipped.

Load test on the live link: 50 of 50 clients received 24 balls, none missing or out of order, at most 0.453 s between the first and last client receiving a ball, and replay was correct.

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health` | `{"status":"ok"}` |
| POST | `/api/auth/signup`, `/api/auth/login` | returns `token`, `user` |
| GET | `/api/matches` | matches with scores |
| GET | `/api/matches/:id/balls?since=<seq>` | balls after `seq` |
| WS | `/ws?matchId=<id>&since=<seq>` | replay, then live |
| POST | `/api/matches/:id/predictions` | `{innings, over, bucket}`, login |
| GET | `/api/matches/:id/predictions/open` | over that can be predicted |
| GET | `/api/matches/:id/leaderboard` | top 20 |
| GET, POST | `/api/matches/:id/chat` | posting needs login |
| POST | `/api/matches/:id/ask` | `{question}`, login |
| GET | `/api/matches/:id/summary` | latest innings summaries |
| POST | `/api/matches/:id/simulate` | restart the match, admin |

Design and trade-offs: [ARCHITECTURE.md](ARCHITECTURE.md).

## AI usage log

Claude (Anthropic) wrote most of the code and these documents, one step at a time. I set up GitHub, Render, Supabase and Gemini, ran each step, tested it on laptop and phone, and committed it. Inside the app, Google Gemini writes commentary and summary sentences, moderates chat and classifies questions.

- 22 Dec: Used Claude for the database schema and init script.
- 22 Dec : Used Claude for authentication, roles and the admin script.
- 23 Dec: Used Claude for the WebSocket hub, replay and load test.
- 23 Dec: Used Claude for predictions, scoring and the leaderboard.
- 23 Dec: Used Claude for fan chat, rate limiting and AI moderation.
- 23 Dec: Used Claude for AI commentary and Ask the match.
- 23 Dec: Used Claude for the frontend and a stricter commentary check.
- 26 Dec: Used Claude for offline scorecard, voice Ask and a stricter commentary check
- 26 Dec: Used Claude for the AI innings summary and its tests
- 26 Dec: Used Claude for contract tests, README, ARCHITECTURE and a stricter summary check

