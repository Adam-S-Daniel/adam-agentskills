#!/usr/bin/env python3
"""Meter check and folder registration for scripted batches of headless runs.

Two subcommands, both reading or editing files in the usage dashboard's
collector folder. Neither calls a model, so neither spends allowance.

  meter     read usage.json and say whether a planned batch fits the week
  register  add a batch's stream folder to config.json under "timeline"

Output never includes anything from config.json except the name given on the
command line (the file holds the collector's gist key).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DEFAULT_CONFIG_DIR = Path("~/.config/ai-usage")
MAX_NAME_LENGTH = 80  # the collector cuts a name at 80 characters
EXIT_GO, EXIT_STOP, EXIT_UNKNOWN = 0, 1, 2
# Both defaults are explained in PURPOSE.md, "The two numbers".
DEFAULT_STOP_AT = 93.0  # percent of the week; the owner's line
DEFAULT_MAX_AGE_MINUTES = 8.0  # a healthy collector's reading has never been this old
MAX_ERROR_LENGTH = 120


class ToolError(Exception):
    """A problem the owner can fix; its message is safe to print."""


def parse_time(text: str) -> datetime:
    """Parse an ISO 8601 time; a time with no offset is taken as UTC."""
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as error:
        raise ToolError(f"not a time: {text!r}") from error
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        raise ToolError(f"{path.name} not found in the config folder") from error
    except (OSError, ValueError) as error:
        raise ToolError(f"{path.name} could not be read as JSON") from error


def find_window(windows: list, window_id: str) -> Optional[dict]:
    for window in windows:
        if isinstance(window, dict) and window.get("id") == window_id:
            return window
    return None


def meter_report(
    usage: object, now: datetime, planned_pct: float, stop_at: float, max_age_minutes: float
) -> tuple[int, list[str]]:
    """Return (exit code, lines to print) for a usage.json document."""
    claude = usage.get("sources", {}).get("claude") if isinstance(usage, dict) else None
    if not isinstance(claude, dict):
        return EXIT_UNKNOWN, ["unknown: no Claude reading in usage.json (has the collector run?)"]
    if not claude.get("ok"):
        # The collector writes its error from a short fixed vocabulary, so it is safe to show.
        error = claude.get("error")
        shown = " ".join(error.split())[:MAX_ERROR_LENGTH] if isinstance(error, str) else ""
        return EXIT_UNKNOWN, [f"unknown: the collector's last fetch failed ({shown or 'no reason given'})"]
    windows = claude.get("windows") or []
    week = find_window(windows, "seven_day")
    if week is None or not isinstance(week.get("used_pct"), (int, float)):
        return EXIT_UNKNOWN, ["unknown: no weekly reading in usage.json"]
    try:
        age_minutes = (now - parse_time(str(claude.get("fetched_at")))).total_seconds() / 60
    except ToolError:
        return EXIT_UNKNOWN, ["unknown: the reading has no time"]
    if age_minutes > max_age_minutes:
        return EXIT_UNKNOWN, [
            f"unknown: the reading is {age_minutes:.0f} minutes old (limit {max_age_minutes:g}); "
            "the collector has not run since"
        ]

    used = float(week["used_pct"])
    lines = [f"weekly meter: {used:.1f}% used"]
    try:
        resets = parse_time(str(week.get("resets_at")))
        period = float(week.get("period_seconds") or 604800)
        pace = min(100.0, max(0.0, 100 * (1 - (resets - now).total_seconds() / period)))
        lines.append(f"even pace today: {pace:.1f}% ({'over' if used > pace else 'under'} by {abs(used - pace):.1f} points)")
    except (ToolError, ValueError):
        pace = None
        lines.append("even pace: unknown (no reset time)")
    session = find_window(windows, "five_hour")
    if session and isinstance(session.get("used_pct"), (int, float)):
        lines.append(f"five-hour meter: {float(session['used_pct']):.1f}% used")

    projected = used + planned_pct
    lines.append(f"planned: {planned_pct:g}% of the week -> {projected:.1f}% (stop line {stop_at:g}%)")
    if projected > stop_at:
        return EXIT_STOP, lines + ["stop: the plan passes the stop line"]
    if pace is not None and used > pace:
        lines.append("warning: already over the even pace; the owner decides")
    return EXIT_GO, lines + ["go"]


def clean_name(raw: str) -> str:
    name = " ".join(raw.split())[:MAX_NAME_LENGTH]
    if not name:
        raise ToolError("--name is empty")
    return name


def register(config_path: Path, name: str, path: Optional[str], wsl: Optional[str]) -> str:
    """Add the experiment to config.json; return what happened."""
    config = read_json(config_path)
    timeline = config.get("timeline") if isinstance(config, dict) else None
    if not isinstance(timeline, dict):
        raise ToolError('"timeline" is not on in config.json; the owner turns it on first')
    experiments = timeline.get("experiments", [])
    if not isinstance(experiments, list):
        raise ToolError('"experiments" in config.json is not a list')
    entry = {"name": name, "path": path} if path else {"name": name, "wsl": wsl}
    for existing in experiments:
        if isinstance(existing, dict) and existing.get("name") == name:
            if existing == entry:
                return "already registered"
            raise ToolError("that name is registered with another folder; use a new name or edit config.json by hand")
    timeline["experiments"] = experiments + [entry]
    handle, temp = tempfile.mkstemp(dir=config_path.parent, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            json.dump(config, out, indent=2, ensure_ascii=False)
            out.write("\n")
        os.replace(temp, config_path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
    return "registered"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    meter = sub.add_parser("meter", help="check the weekly meter against a planned batch")
    meter.add_argument("--config-dir", type=Path, default=DEFAULT_CONFIG_DIR)
    meter.add_argument("--planned-pct", type=float, default=0.0, help="the batch's estimated spend, in %% of the week")
    meter.add_argument(
        "--stop-at", type=float, default=DEFAULT_STOP_AT, help="stop when used plus planned passes this (default %(default)g)"
    )
    meter.add_argument(
        "--max-age-minutes",
        type=float,
        default=DEFAULT_MAX_AGE_MINUTES,
        help="a reading older than this is unknown (default %(default)g)",
    )
    meter.add_argument("--now", help="ISO time to use instead of the clock (tests)")
    reg = sub.add_parser("register", help="add a batch's stream folder to config.json")
    reg.add_argument("--config-dir", type=Path, default=DEFAULT_CONFIG_DIR)
    reg.add_argument("--name", required=True)
    where = reg.add_mutually_exclusive_group(required=True)
    where.add_argument("--path", help="a folder on this machine")
    where.add_argument("--wsl", help="a folder inside WSL, such as ~/experiments/run-a")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    config_dir = args.config_dir.expanduser()
    try:
        if args.command == "meter":
            if args.planned_pct < 0:
                raise ToolError("--planned-pct cannot be negative")
            now = parse_time(args.now) if args.now else datetime.now(timezone.utc)
            code, lines = meter_report(
                read_json(config_dir / "usage.json"), now, args.planned_pct, args.stop_at, args.max_age_minutes
            )
            print("\n".join(lines))
            return code
        print(register(config_dir / "config.json", clean_name(args.name), args.path, args.wsl))
        return 0
    except ToolError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_UNKNOWN if args.command == "meter" else 1


if __name__ == "__main__":
    sys.exit(main())
