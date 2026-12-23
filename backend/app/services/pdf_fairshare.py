"""Fair-share rules for the PDF reader slots (T-A3-14, ticket D8).

Pure functions, no state and no I/O, so the rules can be tested alone. The state (who used how
much reader time, who waits, which slots are busy) lives in `app.services.pdf_isolation`.

The rule is max-min fairness over reader time, with the express lane as the contested resource:

* the reader time a client (the larger of what its account and its IP used in the last 60 s,
  shared through Redis when configured) is its `usage`;
* a free slot goes to the waiter with the LOWEST usage (`order_key`), not to the one that asked
  first or was served last. A client that has used little is served before one that has used a
  lot, however many clients flood the queue;
* a parse that holds the express lane is not interrupted for the first `quantum` seconds. After
  that it is stopped (`should_preempt`) when somebody with lower usage is waiting, so the lane
  changes hands at least every `quantum` seconds while there is demand. Nobody waiting: the
  parse keeps the lane up to the express time box (the lane stays work-conserving).

Guarantee (per API process, per express slot): while a client waits and its usage is the lowest
among the waiters, it gets the next slot that frees up, and that happens at most `quantum`
seconds after the request arrives (plus the time to start the reader). Over a window every client
that keeps asking gets, at the limit, an equal share of the lane time, so with N other clients
flooding it still gets at least 1/(N+1) of it. A general slot is not preempted (a legitimate
long PDF may need the whole time box), so the lane share is the guarantee, not the whole reader.
"""


def order_key(usage: float, last_served: float, since: float) -> tuple[float, float, float]:
    """Sort key of a waiter: least usage first, then least recently served, then first come."""
    return (round(usage, 3), last_served, since)


def should_preempt(
    running_for: float,
    runner_usage: float,
    waiter_usages: list[float],
    quantum: float,
    grace: float = 0.0,
) -> bool:
    """True when a parse that holds an express slot must give it up.

    `runner_usage` is the client's usage including the current run. The parse is stopped once it
    has run `quantum` seconds and a waiter has used less than the runner. `grace` (seconds) is
    given to a run that is making progress (it keeps its turn while it is at most `grace` ahead
    of the lightest waiter); a run that is stuck gets none.
    """
    if running_for < quantum:
        return False
    return any(u < runner_usage - grace for u in waiter_usages)
