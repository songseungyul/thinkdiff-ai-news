"""Calendar dates used to name and look up digests."""

from datetime import date, datetime


def digest_today() -> date:
    """Today in the machine's local time zone (set TZ to override it on POSIX).

    Digests are named for the reader's day: a UTC date would file a morning
    run in Asia under the previous day and overwrite that day's digest.
    """
    return datetime.now().astimezone().date()
