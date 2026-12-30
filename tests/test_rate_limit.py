import time

from utils.rate_limit import SlidingWindowLimiter


def test_requests_over_the_limit_wait_for_a_free_place():
    limiter = SlidingWindowLimiter(per_minute=2, window=0.3)
    start = time.monotonic()
    assert limiter.acquire() and limiter.acquire()
    assert not limiter.acquire(blocking=False)
    assert limiter.acquire()
    assert time.monotonic() - start >= 0.29
