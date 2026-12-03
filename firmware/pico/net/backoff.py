class Backoff:
    """Exponential backoff: 1, 2, 4 ... max_s seconds between attempts."""

    def __init__(self, base_s=1, max_s=60):
        self.base, self.max = base_s, max_s
        self.reset()

    def reset(self):
        self.delay = self.base
        self.next_at = 0

    def ready(self, now_s):
        return now_s >= self.next_at

    def failed(self, now_s):
        self.next_at = now_s + self.delay
        self.delay = min(self.max, self.delay * 2)
