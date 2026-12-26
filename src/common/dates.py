"""Local dates and times shown to digest readers."""

from datetime import date, datetime


def digest_today() -> date:
    """Today in the machine's local time zone (set TZ to override it on POSIX).

    Digests are named for the reader's day: a UTC date would file a morning
    run in Asia under the previous day and overwrite that day's digest.
    """
    return datetime.now().astimezone().date()


def local_time(moment: datetime) -> datetime:
    """Convert a timestamp to the machine's local time zone, matching digest_today()."""
    return moment.astimezone()
