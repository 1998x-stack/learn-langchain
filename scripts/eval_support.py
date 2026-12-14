"""Shared request admission control for opt-in live evaluation.
Counts transport invocations, not successful model replies. A failed request
still consumes budget. No implicit retries; a retry must reserve another slot.
"""
from threading import Lock

class BudgetExhausted(RuntimeError):
    pass

class RequestBudget:
    def __init__(self, limit):
        if type(limit) is not int or limit < 1:
            raise ValueError("request limit must be a positive integer")
        self.limit = limit
        self._used = 0
        self._lock = Lock()

    @property
    def used(self):
        with self._lock:
            return self._used

    def reserve(self):
        with self._lock:
            if self._used >= self.limit:
                raise BudgetExhausted("HTTP request budget exhausted")
            self._used += 1

    def wrap(self, transport):
        def send(*args, **kwargs):
            self.reserve()
            return transport(*args, **kwargs)
        return send
