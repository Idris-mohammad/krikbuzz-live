import asyncio
import json
import sys
import time

from websockets.asyncio.client import connect

BASE = sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8000"
URL = f"{BASE}/ws?matchId=demo"
CLIENTS = 50
SECONDS = 60


async def fan(log):
    async with connect(URL, open_timeout=90) as ws:
        try:
            async with asyncio.timeout(SECONDS):
                async for raw in ws:
                    message = json.loads(raw)
                    if message["type"] == "ball":
                        log.append((message["seq"], time.perf_counter()))
        except TimeoutError:
            pass


async def main():
    logs = [[] for _ in range(CLIENTS)]
    results = await asyncio.gather(*(fan(log) for log in logs), return_exceptions=True)
    errors = [r for r in results if r is not None]
    good = [log for log in logs if log]
    print(f"clients that received balls: {len(good)}/{CLIENTS}, errors: {len(errors)}")
    if errors:
        print("first error:", repr(errors[0]))
    if not good:
        return

    # Compare only the balls sent while every client was connected.
    start = max(log[0][0] for log in good)
    end = min(log[-1][0] for log in good)
    times = [dict(log) for log in good]
    missing = sum(seq not in t for seq in range(start, end + 1) for t in times)
    unordered = 0
    for log in good:
        seqs = [seq for seq, _ in log]
        unordered += seqs != sorted(set(seqs))
    spreads = [
        max(t[seq] for t in times) - min(t[seq] for t in times)
        for seq in range(start, end + 1)
        if all(seq in t for t in times)
    ]
    print(f"balls compared: {end - start + 1}")
    print(f"missing: {missing}, clients out of order: {unordered}")
    print(f"slowest gap between first and last client: {max(spreads, default=0):.3f} s")

    # Reconnect: pretend we missed the last 10 balls.
    since = max(end - 10, 0)
    async with connect(f"{URL}&since={since}", open_timeout=90) as ws:
        got = []
        while len(got) < 10:
            message = json.loads(await ws.recv())
            if message["type"] == "ball":
                got.append(message["seq"])
    print("replay correct:", got == list(range(since + 1, since + 11)))


asyncio.run(main())
