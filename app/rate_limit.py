import time
from ipaddress import ip_address, ip_network

from fastapi import HTTPException, Request

MINUTE, DAY = 60, 86_400
LIMITS = {MINUTE: 3, DAY: 20}  # window in seconds: LLM requests allowed per user
MAX_TRACKED_USERS = 10_000

# In memory: resets on restart and is per process, so run a single uvicorn worker.
# No lock needed: check_rate_limit never awaits, so the event loop runs it as one step.
_history: dict[str, list[float]] = {}


def _user_key(host: str) -> str:
    """One IPv6 user usually controls a whole /64, so count it as a single user."""
    try:
        ip = ip_address(host)
    except ValueError:
        return host
    if ip.version == 4:
        return host
    return str(ip.ipv4_mapped or ip_network((ip, 64), strict=False))


def check_rate_limit(request: Request) -> None:
    """Record this request, or raise a 429 if the user is over a limit."""
    key = _user_key(request.client.host if request.client else 'unknown')
    now = time.monotonic()

    if len(_history) >= MAX_TRACKED_USERS:
        for k in [k for k, times in _history.items() if now - times[-1] >= DAY]:
            del _history[k]

    times = [t for t in _history.get(key, []) if now - t < DAY]
    for window, limit in LIMITS.items():
        recent = [t for t in times if now - t < window]
        if len(recent) >= limit:
            retry_after = int(recent[-limit] + window - now) + 1
            wait = 'in a minute' if window == MINUTE else 'tomorrow'
            raise HTTPException(
                429, f'You have reached the limit of {limit} requests. Please try again {wait}.',
                headers={'Retry-After': str(retry_after)})
    _history[key] = times + [now]
