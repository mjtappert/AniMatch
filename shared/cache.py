"""Disk cache helpers: how old a cached file is, and markers that pause a provider for a while."""

import time

HOUR = 60 * 60
DAY = 24 * HOUR
WEEK = 7 * DAY


def age(path):
    """Seconds since `path` was written, or None when it does not exist."""
    try:
        return time.time() - path.stat().st_mtime
    except OSError:
        return None


def fresh(path, max_age):
    found = age(path)
    return found is not None and found < max_age


def mark(path):
    """Record now in `path`, such as when a provider bans requests."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(time.time()), encoding="utf-8")


def paused_for(path, seconds):
    """Seconds left of a pause of `seconds` that began when `path` was marked, or 0. An expired marker is removed."""
    try:
        since = float(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0
    left = since + seconds - time.time()
    if left > 0:
        return left
    path.unlink(missing_ok=True)
    return 0
