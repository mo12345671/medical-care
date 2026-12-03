"""Small ring buffer for readings that could not be sent during a short disconnect."""


class Outbox:
    def __init__(self, capacity=120):     # 10 min at 5 s
        self.capacity = capacity
        self.items = []
        self.dropped = 0

    def push(self, payload):
        self.items.append(payload)
        if len(self.items) > self.capacity:
            self.items.pop(0)               # keep the newest
            self.dropped += 1

    def __len__(self):
        return len(self.items)

    def flush(self, send):
        """send(payload) -> bool. Stops at the first failure so order is kept."""
        sent = 0
        while self.items:
            if not send(self.items[0]):
                break
            self.items.pop(0)
            sent += 1
        return sent
