import json
import queue
import time


class SSEBus:
    """
    Simple pub/sub event bus for Server-Sent Events.
    
    Clients subscribe by calling listen() which returns a Queue.
    Publishers call publish() to send events to all connected clients.
    """

    def __init__(self):
        self.listeners = []

    def listen(self):
        """Create a new listener queue and register it."""
        q = queue.Queue(maxsize=50)
        self.listeners.append(q)
        return q

    def publish(self, event_type, data):
        """
        Send an event to all connected listeners.
        Dead listeners (full queues) are removed automatically.
        """
        event = {
            "event": event_type,
            "data": data,
            "timestamp": time.time()
        }

        dead = []
        for i, q in enumerate(self.listeners):
            try:
                q.put_nowait(event)
            except queue.Full:
                dead.append(i)

        # Clean up dead listeners (iterate in reverse to preserve indices)
        for i in reversed(dead):
            self.listeners.pop(i)

    def stream(self, listener_queue):
        """
        Generator that yields SSE-formatted events.
        Used by Flask to stream responses.
        """
        try:
            while True:
                try:
                    event = listener_queue.get(timeout=30)
                    yield f"data: {json.dumps(event)}\n\n"
                except queue.Empty:
                    # Send keepalive comment to prevent connection timeout
                    yield ": keepalive\n\n"
        except GeneratorExit:
            # Client disconnected — remove their queue
            if listener_queue in self.listeners:
                self.listeners.remove(listener_queue)


# Single global instance — all routes import this same object
sse_bus = SSEBus()