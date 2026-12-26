# Architecture

```mermaid
flowchart LR
  Phone["Web client (HTML, CSS, JS, service worker)"]
  subgraph Server["One FastAPI service on Render"]
    API["REST API"]
    Sim["Ball simulator"]
    Hub["WebSocket hub (one queue per fan)"]
    AI["AI helpers"]
  end
  DB[("Supabase Postgres")]
  LLM["Google Gemini"]

  Phone -- "HTTPS" --> API
  Hub -- "WebSocket" --> Phone
  Sim -- "1. save ball" --> DB
  Sim -- "2. publish" --> Hub
  Sim -. "background" .-> AI
  API --> DB
  API --> Hub
  API --> AI
  AI --> LLM
  AI -. "commentary, summary" .-> Hub
```

## Data model

| Table | Holds | Key rules |
|---|---|---|
| `users` | email, password hash (bcrypt), name, role | |
| `matches` | the two teams | |
| `balls` | game, innings, over, ball, batter, bowler, runs, extras, wicket, commentary | primary key (match, seq) |
| `predictions` | user, game, innings, over, bucket, points | unique per user and over |
| `chat_messages` | user, match, text, time | |

Scores are not stored. They are calculated from `balls`, so there is one source of truth.

## How the main parts work

**No missed balls.** Every ball gets an increasing `seq` and is saved before it is sent. A reconnecting client sends the last `seq` it has. The server joins it to the hub first, so new balls queue up, then replays the stored balls, then sends the queue, skipping anything already replayed. The client also reconnects after 12 seconds of silence.

**Predictions.** Only the next over is open. The insert happens only if no ball of that over exists, in the same SQL statement, and a unique constraint stops a second guess. 10 points for the right bucket, 3 for a neighbouring one.

**AI never owns the numbers.**
- Commentary: a rule-based line is saved with every ball, so the feed never waits. An AI line replaces it only if it passes checks on numbers, names, places and claims about earlier balls.
- Ask: the AI only picks what is being asked. Python calculates the answer from stored balls, or refuses.
- Summary: Python computes the result and 3 highlights. The AI adds one sentence with no numbers or results.
- Moderation: a word list first, then the AI.

## Trade-offs

| Choice | Why | Cost |
|---|---|---|
| One service, in-memory hub and rate limiter | Simple, free to host | Cannot run a second instance yet |
| Plain HTML, CSS, JS | No build step, small download | More manual screen updates |
| AI commentary in batches of 4, only with viewers | Stays within the free quota | AI line arrives a few seconds late |
| Moderation falls back to the word list if the AI is down | Chat keeps working | Subtle abuse can get through then |
| Text checks on AI output | Cheap and fast | Cannot verify every phrase |
| Login token in `localStorage` | Simple | Readable by script if the page had an XSS flaw; user text is only set with `textContent` |
| Simplified cricket | Enough to show the system | No byes, run-outs or free hits |
| Summary sentence kept in memory | No extra table | Lost on restart; highlights are rebuilt |
| Ask covers the current game only | Clear scope | No history questions |

## What breaks first at 100,000 fans

1. **The single server.** It holds every WebSocket and sends every message itself. Fix: several instances, with Redis pub/sub carrying each ball to all of them.
2. **Database connections.** The pool has 5, and each new visitor reads the match and balls. Fix: cache the current score and recent balls in memory or Redis.
3. **AI limits.** Chat moderation and Ask call the AI per request. Fix: a paid tier, a queue, and caching repeated questions. Commentary is already one call for all fans.
4. **Per-instance memory.** Rate limits must move to Redis, and the simulator must run in exactly one place.
