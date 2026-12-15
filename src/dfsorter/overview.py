from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from stat import S_ISREG

from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

translate = QCoreApplication.translate

PERIOD_DAYS = {
    QT_TRANSLATE_NOOP("overview", "7 days"): 7,
    QT_TRANSLATE_NOOP("overview", "30 days"): 30,
    QT_TRANSLATE_NOOP("overview", "3 months"): 90,
    QT_TRANSLATE_NOOP("overview", "6 months"): 180,
    QT_TRANSLATE_NOOP("overview", "1 year"): 365,
    QT_TRANSLATE_NOOP("overview", "All time"): None,
}


def capture_datetime(clip, media_info, stat_for=None):
    created = media_info.get(clip["source_path"], {}).get("created")
    if created:
        try:
            value = datetime.fromisoformat(created.replace("Z", "+00:00"))
            return value.replace(tzinfo=value.tzinfo or timezone.utc).astimezone(timezone.utc)
        except (TypeError, ValueError):
            pass
    try:
        source = clip["source_path"]
        stamp = stat_for(source) if stat_for else Path(source).stat()
        return datetime.fromtimestamp(stamp.st_ctime, timezone.utc) if stamp else None
    except OSError:
        return None


def _capture_age(captured, current_time):
    now = (current_time or datetime.now().astimezone()).astimezone()
    local = captured.astimezone(now.tzinfo)
    seconds = max(0, (now - local).total_seconds())
    days = (now.date() - local.date()).days
    if days < 1:
        if seconds < 60:
            return 0, "minute"
        if seconds < 3600:
            return int(seconds // 60), "minute"
        return int(seconds // 3600), "hour"
    if days < 30:
        return days, "day"
    if days < 365:
        return days // 30, "month"
    return days // 365, "year"


def relative_capture_time(captured, current_time=None):
    if captured is None:
        return translate("overview", "Date unavailable")
    count, unit = _capture_age(captured, current_time)
    if count == 0:
        return translate("overview", "Just now")
    if (count, unit) == (1, "day"):
        return translate("overview", "Yesterday")
    labels = {
        "minute": (
            translate("overview", "{count} minute ago"),
            translate("overview", "{count} minutes ago"),
        ),
        "hour": (
            translate("overview", "{count} hour ago"),
            translate("overview", "{count} hours ago"),
        ),
        "day": (
            translate("overview", "{count} day ago"),
            translate("overview", "{count} days ago"),
        ),
        "month": (
            translate("overview", "{count} month ago"),
            translate("overview", "{count} months ago"),
        ),
        "year": (
            translate("overview", "{count} year ago"),
            translate("overview", "{count} years ago"),
        ),
    }
    singular, plural = labels[unit]
    return (singular if count == 1 else plural).format(count=count)


def compact_capture_time(captured, current_time=None):
    """Short relative label for the right edge of Home and Session cards."""
    if captured is None:
        return "—"
    count, unit = _capture_age(captured, current_time)
    if count == 0:
        return translate("overview", "now")
    return {
        "minute": translate("overview", "{count}m ago"),
        "hour": translate("overview", "{count}h ago"),
        "day": translate("overview", "{count}d ago"),
        "month": translate("overview", "{count}mo ago"),
        "year": translate("overview", "{count}y ago"),
    }[unit].format(count=count)


def capture_period_bounds(period, current_time=None):
    days = PERIOD_DAYS[period]
    if days is None:
        return None
    now = (current_time or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return now - timedelta(days=days), now


def library_overview(clips, media_info, period="All time", current_time=None, stat_for=None):
    bounds = capture_period_bounds(period, current_time)
    counts = {}
    sizes = Counter()
    undated = 0
    unavailable = 0
    for clip in clips:
        try:
            source = clip["source_path"]
            stamp = stat_for(source) if stat_for else Path(source).stat()
        except OSError:
            stamp = None
        if stamp is None or not S_ISREG(stamp.st_mode):
            unavailable += 1
            continue
        captured = capture_datetime(clip, media_info, stat_for)
        if captured is None:
            undated += 1
            if bounds is not None:
                continue
        elif bounds is not None and not bounds[0] <= captured <= bounds[1]:
            continue
        game = clip["game"] or translate("overview", "Uncategorized")
        state = clip["triage"] or "pending"
        counts.setdefault(game, Counter())[state] += 1
        sizes[game] += stamp.st_size

    total = Counter()
    for game_counts in counts.values():
        total.update(game_counts)
    rows = sorted(
        counts.items(),
        key=lambda item: (
            item[0] == "Uncategorized",
            -sum(item[1].values()),
            item[0].casefold(),
        ),
    )
    return total, rows, undated, unavailable, sizes
