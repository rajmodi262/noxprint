"""Rolling statistics that do not sort every window again."""

from collections import defaultdict, deque
from heapq import heappop, heappush


def rolling_max(x, n):
    """Monotonic queue: each reading enters and leaves once, so O(N) time and O(n) memory."""
    if n < 1:
        raise ValueError("The window needs at least one reading.")
    q, out = deque(), []  # indexes; their values only fall from front to back
    for i, v in enumerate(x):
        while q and x[q[-1]] <= v:
            q.pop()  # an older, smaller reading can never be the maximum again
        q.append(i)
        if q[0] <= i - n:
            q.popleft()
        if i >= n - 1:
            out.append(x[q[0]])
    return out


def rolling_median(x, n):
    """Two heaps with delayed deletion: O(N log N) time. Old entries leave a heap only at its top, so memory is O(N) at worst."""
    if n < 1:
        raise ValueError("The window needs at least one reading.")
    low, high, gone = [], [], defaultdict(int)  # low: max-heap as (-v, i); high: min-heap as (v, i)
    n_low = n_high = 0
    out = []

    def clean(h):
        while h and gone.get(h[0][1]):
            del gone[h[0][1]]
            heappop(h)

    side = {}
    for i, v in enumerate(x):
        if low and v > -low[0][0]:
            heappush(high, (v, i))
            side[i] = 1
            n_high += 1
        else:
            heappush(low, (-v, i))
            side[i] = 0
            n_low += 1
        if i >= n:  # the oldest reading leaves now, its heap entry goes later
            if side.pop(i - n):
                n_high -= 1
            else:
                n_low -= 1
            gone[i - n] = 1
        clean(low)
        clean(high)
        while n_low > n_high + 1:
            a, k = heappop(low)
            heappush(high, (-a, k))
            side[k] = 1
            n_low -= 1
            n_high += 1
            clean(low)
        while n_high > n_low:
            a, k = heappop(high)
            heappush(low, (-a, k))
            side[k] = 0
            n_high -= 1
            n_low += 1
            clean(high)
        if i >= n - 1:
            out.append(-low[0][0] if n % 2 else (-low[0][0] + high[0][0]) / 2)
    return out
