"""Build the public iCalendar feed from the event data in oakland-chess.org."""

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DAYS = ("SU", "MO", "TU", "WE", "TH", "FR", "SA")
HEADER = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Oakland Chess Calendar//EN
CALSCALE:GREGORIAN
X-WR-CALNAME:Oakland Chess Calendar
X-WR-TIMEZONE:America/Los_Angeles
BEGIN:VTIMEZONE
TZID:America/Los_Angeles
BEGIN:DAYLIGHT
DTSTART:20070311T020000
TZOFFSETFROM:-0800
TZOFFSETTO:-0700
TZNAME:PDT
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU
END:DAYLIGHT
BEGIN:STANDARD
DTSTART:20071104T020000
TZOFFSETFROM:-0700
TZOFFSETTO:-0800
TZNAME:PST
RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU
END:STANDARD
END:VTIMEZONE"""


def escape(text):
    return (text.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")
            .replace("\r", "").replace("\n", "\\n"))


def fold(line):
    """Fold at 75 octets without splitting a UTF-8 character."""
    width = 0
    for char in line:
        size = len(char.encode())
        if width + size > 75:
            yield "\r\n "
            width = 1
        yield char
        width += size
    yield "\r\n"


def schedule(game):
    if "dates" in game:
        for value in game["dates"]:
            yield date.fromisoformat(value), None
        return
    day = game["day"]
    weeks = game.get("weeks")
    if day not in range(7) or (weeks is not None and
                               (not weeks or any(w not in range(1, 6) for w in weeks))):
        raise ValueError(f"Invalid recurrence for {game['id']}")
    first = date.fromisoformat(game.get("from", "2026-12-01"))
    first += timedelta(days=(day - first.isoweekday()) % 7)
    if weeks:
        while (first.day - 1) // 7 + 1 not in weeks:
            first += timedelta(days=7)
        yield first, "FREQ=MONTHLY;BYDAY=" + ",".join(f"{w}{DAYS[day]}" for w in weeks)
    else:
        yield first, "FREQ=WEEKLY;BYDAY=" + DAYS[day]


def calendar_feed(source):
    block = re.search(r'<script type="application/json" id="games">(.*?)</script>', source, re.S)
    games = json.loads(block[1]) if block else None
    if not games:
        raise ValueError("Missing Oakland chess schedule")
    lines = HEADER.splitlines()
    published = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    seen = set()
    for game in games:
        venue, address, url = game["venue"]
        city = game.get("city", "Oakland")
        start, end = game.get("start"), game.get("end")
        for value in (start, end):
            if value:
                datetime.strptime(value, "%H:%M")
        if end and (not start or start >= end):
            raise ValueError(f"Invalid time range for {game['id']}")
        details = " ".join(filter(None, (game.get("signup"), game.get("fee"), game["info"], url)))
        title = game["title"]
        if game["site"] not in title:
            title += " — " + game["site"]
        if not start:
            title = "Evening · " + title

        for when, rule in schedule(game):
            # Preserve the original subscription UIDs, including the legacy suffix.
            uid = game["id"] + ("" if rule else f"-{when.isoformat()}")
            if uid in seen or not re.fullmatch(r"[\w-]+", uid):
                raise ValueError(f"Invalid or duplicate event ID: {uid}")
            seen.add(uid)
            lines.extend(("BEGIN:VEVENT", f"UID:{uid}@oakland-chess.celorga.io", "DTSTAMP:" + published))
            param = ";TZID=America/Los_Angeles:" if start else ";VALUE=DATE:"
            clock = "T" + start.replace(":", "") + "00" if start else ""
            lines.append("DTSTART" + param + when.strftime("%Y%m%d") + clock)
            if end:
                lines.append("DTEND" + param + when.strftime("%Y%m%dT") + end.replace(":", "") + "00")
            elif start:
                lines.append("DURATION:PT1H")
            if rule:
                lines.append("RRULE:" + rule)
            for skip in game.get("skip", []):
                lines.append("EXDATE" + param + date.fromisoformat(skip).strftime("%Y%m%d") + clock)
            lines.extend(("SUMMARY:" + escape(title),
                          "LOCATION:" + escape(f"{venue}, {address}, {city}, CA"),
                          "DESCRIPTION:" + escape(details), "URL:" + url,
                          "TRANSP:TRANSPARENT", "END:VEVENT"))
    lines.append("END:VCALENDAR")
    return "".join(part for line in lines for part in fold(line)).encode()


def build():
    feed = calendar_feed((ROOT / "oakland-chess.org").read_text(encoding="utf-8"))
    path = ROOT / "docs" / "oakland-chess.ics"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(feed)


if __name__ == "__main__":
    build()
