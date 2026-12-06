"""Agent surfaces — DRAFT read-only data contract for bot-surface metrics.

DRAFT / PROPOSAL.  The real location and format of bot transcripts and receipts
is still unspecified.  This module defines a *draft* layout and the claim
labelling rules, and nothing more.  Sources are configurable and absent by
default; when a source is absent, empty, or unreadable every metric is returned
as ``Open`` with a ``None`` value.  No data is ever invented.

Draft source layout (one optional directory root, configured by the caller)::

    <source>/
        <bot-name>/
            transcripts/   # any files; newest mtime is the last-turn proxy
            receipts/
                in_flight/ # one entry per review currently in flight

Claim labels (``claim_label``), per metric:

* ``Exact``    — a literal count of entries in a directory listing.
* ``Observed`` — derived from file modification times or listings (timestamps,
  recency windows, running/idle classification).  Transcript and receipt
  *contents* are never read or parsed.
* ``Open``     — source unspecified, absent, empty, unreadable, or the layout
  is not followed.  The value is ``None``.

Authority: read-only (``scandir``/``stat`` only; nothing is created, modified,
or deleted) and recommend-only.  Never grants mutation or authorization
authority.  Symlinks are not followed.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

SCHEMA = "cortex-agent-surfaces/0.1-draft"
DRAFT = True
AUTHORITY = "recommend_only"

EXACT = "Exact"
OBSERVED = "Observed"
OPEN = "Open"
CLAIM_LABELS = (EXACT, OBSERVED, OPEN)

TRANSCRIPTS_DIR = "transcripts"
RECEIPTS_DIR = "receipts"
IN_FLIGHT_DIR = "in_flight"

# A transcript touched within this window is classified "running" (Observed
# heuristic only: mtime recency is not proof a bot process is alive).
RUNNING_WINDOW_S = 300.0
# A transcript touched within this window counts as an "active" bot.
ACTIVE_WINDOW_S = 3600.0
# Bound directory scans so a huge directory cannot stall a connect pass.
MAX_ENTRIES_PER_DIR = 10000

CLAIM_BOUNDARY = (
    "Agent-surface metrics are DRAFT local read-only telemetry from a "
    "caller-configured directory; the real source location/format is unspecified. "
    "Not bot health, not liveness proof, and not mutation or authorization authority."
)

_BOUNDARIES = {
    "bot_count": (
        "Literal count of bot subdirectories in the configured source listing; "
        "says nothing about whether any bot is active."
    ),
    "active_bots": (
        "Count of bots whose newest transcript mtime is within the active window; "
        "timestamp-derived, not proof of activity."
    ),
    "last_turn_at": (
        "Newest transcript file mtime (epoch seconds) as a last-turn proxy; "
        "transcript contents are not read."
    ),
    "in_flight_reviews": (
        "Literal count of entries under receipts/in_flight/ in the draft layout; "
        "entries are not verified to be live reviews."
    ),
    "running_bots": (
        "Bots whose newest transcript mtime is within the running window; "
        "mtime recency only, not process liveness."
    ),
    "idle_bots": (
        "Bots with a transcript older than the running window; "
        "mtime recency only, not a statement that the bot is stopped."
    ),
    "status": (
        "running/idle from newest transcript mtime recency only; not process liveness."
    ),
}


def _metric(
    name: str, value: Any, label: str, *, note: str | None = None
) -> dict[str, Any]:
    if value is None:
        label = OPEN
    out = {
        "value": value,
        "claim_label": label,
        "claim_boundary": _BOUNDARIES[name],
    }
    if label == OPEN and note:
        out["open_reason"] = note
    return out


def _list_dir(path: Path) -> tuple[list[os.DirEntry], str | None]:
    """Read-only listing. Returns (entries, error) — never raises."""

    try:
        entries: list[os.DirEntry] = []
        with os.scandir(path) as it:
            for entry in it:
                entries.append(entry)
                if len(entries) >= MAX_ENTRIES_PER_DIR:
                    break
        return entries, None
    except FileNotFoundError:
        return [], "absent"
    except (OSError, ValueError) as exc:
        return [], f"unreadable:{type(exc).__name__}"


def _is_dir(entry: os.DirEntry) -> bool:
    try:
        return entry.is_dir(follow_symlinks=False)
    except OSError:
        return False


def _newest_mtime(directory: Path) -> float | None:
    entries, error = _list_dir(directory)
    if error:
        return None
    newest: float | None = None
    for entry in entries:
        try:
            if entry.is_symlink():
                continue
            if not entry.is_file(follow_symlinks=False):
                continue
            mtime = entry.stat(follow_symlinks=False).st_mtime
        except OSError:
            continue
        if newest is None or mtime > newest:
            newest = mtime
    return newest


def _count_entries(directory: Path) -> int | None:
    entries, error = _list_dir(directory)
    if error:
        return None
    return len(entries)


def _open_report(state: str, source: str | None, reason: str) -> dict[str, Any]:
    names = (
        "bot_count",
        "active_bots",
        "last_turn_at",
        "in_flight_reviews",
        "running_bots",
        "idle_bots",
    )
    return {
        "schema_version": SCHEMA,
        "draft": DRAFT,
        "authority": AUTHORITY,
        "read_only": True,
        "source": {"configured": source is not None, "path": source, "state": state},
        "metrics": {n: _metric(n, None, OPEN, note=reason) for n in names},
        "bots": [],
        "claim_boundary": CLAIM_BOUNDARY,
    }


def collect_agent_surfaces(
    source: str | os.PathLike[str] | None = None,
    *,
    now: float | None = None,
    running_window_s: float = RUNNING_WINDOW_S,
    active_window_s: float = ACTIVE_WINDOW_S,
) -> dict[str, Any]:
    """Collect bot-surface metrics from a configured directory (read-only).

    ``source=None`` (the default) means no source is configured: every metric
    is ``Open`` with a ``None`` value.  Never raises on bad input.
    """

    if source is None or str(source) == "":
        return _open_report("unconfigured", None, "source_unspecified")
    root = Path(source)
    source_str = str(root)
    try:
        entries, error = _list_dir(root)
    except Exception as exc:  # defensive: contract must never break a pass
        return _open_report("unreadable", source_str, f"unreadable:{type(exc).__name__}")
    if error:
        state = "absent" if error == "absent" else "unreadable"
        return _open_report(state, source_str, error)
    bot_entries = sorted(
        (e for e in entries if _is_dir(e)), key=lambda e: e.name
    )
    if not bot_entries:
        return _open_report("empty", source_str, "source_empty")

    now = time.time() if now is None else float(now)
    bots: list[dict[str, Any]] = []
    last_turns: list[float] = []
    in_flight_total = 0
    in_flight_seen = 0
    running = idle = active = 0

    for entry in bot_entries:
        bot_dir = Path(entry.path)
        newest = _newest_mtime(bot_dir / TRANSCRIPTS_DIR)
        in_flight = _count_entries(bot_dir / RECEIPTS_DIR / IN_FLIGHT_DIR)
        if newest is None:
            status = None
            last_turn_metric = _metric(
                "last_turn_at", None, OPEN, note="no_transcript_files"
            )
            status_metric = _metric("status", None, OPEN, note="no_transcript_files")
        else:
            last_turns.append(newest)
            age = max(0.0, now - newest)
            status = "running" if age <= running_window_s else "idle"
            running += status == "running"
            idle += status == "idle"
            active += age <= active_window_s
            last_turn_metric = _metric("last_turn_at", newest, OBSERVED)
            status_metric = _metric("status", status, OBSERVED)
        if in_flight is not None:
            in_flight_total += in_flight
            in_flight_seen += 1
        bots.append(
            {
                "name": entry.name,
                "last_turn_at": last_turn_metric,
                "status": status_metric,
                "in_flight_reviews": _metric(
                    "in_flight_reviews",
                    in_flight,
                    EXACT,
                    note="receipts/in_flight_not_present",
                ),
            }
        )

    have_status = bool(last_turns)
    no_ts = "no_transcript_files"
    metrics = {
        "bot_count": _metric("bot_count", len(bot_entries), EXACT),
        "active_bots": _metric(
            "active_bots", active if have_status else None, OBSERVED, note=no_ts
        ),
        "last_turn_at": _metric(
            "last_turn_at", max(last_turns) if have_status else None, OBSERVED, note=no_ts
        ),
        "in_flight_reviews": _metric(
            "in_flight_reviews",
            in_flight_total if in_flight_seen else None,
            EXACT,
            note="receipts/in_flight_not_present",
        ),
        "running_bots": _metric(
            "running_bots", running if have_status else None, OBSERVED, note=no_ts
        ),
        "idle_bots": _metric(
            "idle_bots", idle if have_status else None, OBSERVED, note=no_ts
        ),
    }
    return {
        "schema_version": SCHEMA,
        "draft": DRAFT,
        "authority": AUTHORITY,
        "read_only": True,
        "source": {"configured": True, "path": source_str, "state": "ok"},
        "metrics": metrics,
        "bots": bots,
        "claim_boundary": CLAIM_BOUNDARY,
    }
