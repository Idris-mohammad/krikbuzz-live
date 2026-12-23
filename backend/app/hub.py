import asyncio
import json


class Hub:
    """Keeps one message queue for each connected fan."""

    def __init__(self):
        self.rooms = {}

    def join(self, match_id):
        queue = asyncio.Queue(maxsize=500)
        self.rooms.setdefault(match_id, set()).add(queue)
        return queue

    def leave(self, match_id, queue):
        self.rooms.get(match_id, set()).discard(queue)

    def publish(self, match_id, message):
        text = json.dumps(message)
        for queue in list(self.rooms.get(match_id, ())):
            if queue.full():  # too slow: disconnect, it can reconnect with since
                self.leave(match_id, queue)
                queue.get_nowait()
                queue.put_nowait(None)
            else:
                queue.put_nowait((message.get("seq"), text))  # chat has no seq


hub = Hub()
