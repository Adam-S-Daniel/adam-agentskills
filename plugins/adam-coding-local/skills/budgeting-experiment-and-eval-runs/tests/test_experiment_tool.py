"""Exercise the meter check and registration against invented temporary folders."""

import importlib.util
import json
from datetime import timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "experiment_tool.py"
_spec = importlib.util.spec_from_file_location("experiment_tool", SCRIPT)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

NOW = "2026-01-07T12:00:00Z"  # 3.5 days before the weekly reset in usage(): the even pace is 50%


def usage(week_pct=40.0, fetched="2026-01-07T11:55:00Z", ok=True, five=10.0, windows=None, error=None):
    doc = windows or [
        {"id": "five_hour", "used_pct": five, "resets_at": "2026-01-07T15:00:00Z", "period_seconds": 18000},
        {"id": "seven_day", "used_pct": week_pct, "resets_at": "2026-01-11T00:00:00Z", "period_seconds": 604800},
    ]
    claude = {"ok": ok, "fetched_at": fetched, "windows": doc}
    if error is not None:
        claude["error"] = error
    return {"sources": {"claude": claude}}


def check(doc, planned=0.0, stop_at=None, max_age=None):
    stop_at = tool.DEFAULT_STOP_AT if stop_at is None else stop_at
    max_age = tool.DEFAULT_MAX_AGE_MINUTES if max_age is None else max_age
    return tool.meter_report(doc, tool.parse_time(NOW), planned, stop_at, max_age)


def minutes_before_now(minutes):
    return (tool.parse_time(NOW) - timedelta(minutes=minutes)).isoformat()


def test_go_under_pace():
    code, lines = check(usage(week_pct=40.0), planned=5.0)
    assert code == 0
    assert lines[-1] == "go"
    assert "weekly meter: 40.0% used" in lines
    assert any("under by" in line for line in lines)


def test_stop_when_plan_passes_the_line():
    code, lines = check(usage(week_pct=88.0), planned=6.0)
    assert code == 1
    assert lines[-1].startswith("stop")


def test_the_default_stop_line_is_93_percent_of_the_week():
    assert tool.DEFAULT_STOP_AT == 93.0
    assert check(usage(week_pct=85.0), planned=6.0)[0] == 0  # 91: stopped when the line was 90
    assert check(usage(week_pct=85.0), planned=8.0)[0] == 0  # exactly 93 is not past the line
    assert check(usage(week_pct=85.0), planned=8.5)[0] == 1


def test_the_default_age_limit_is_8_minutes():
    # PURPOSE.md, "How the 8 minutes was derived": change the number only with new data.
    assert tool.DEFAULT_MAX_AGE_MINUTES == 8.0
    assert check(usage(fetched=minutes_before_now(7.6)))[0] == 0  # the oldest healthy reading seen
    assert check(usage(fetched=minutes_before_now(10)))[0] == 2  # one missed collector run


def test_a_failed_fetch_is_unknown_and_shows_the_collectors_reason():
    # The collector keeps the last good reading beside ok: false, so a fresh time must not rescue it.
    doc = usage(ok=False, fetched=minutes_before_now(1), error="claude: Claude Code login expired;\n open Claude Code to renew it")
    code, lines = check(doc)
    assert code == 2
    assert lines == ["unknown: the collector's last fetch failed (claude: Claude Code login expired; open Claude Code to renew it)"]
    assert check(usage(ok=False))[1] == ["unknown: the collector's last fetch failed (no reason given)"]
    long_reason = check(usage(ok=False, error="x" * 500))[1][0]
    assert len(long_reason) < 200
    assert check(usage(ok=False, error={"not": "text"}))[1][0].endswith("(no reason given)")


def test_a_reading_at_the_age_limit_counts_and_one_past_it_is_unknown():
    limit = tool.DEFAULT_MAX_AGE_MINUTES
    assert check(usage(fetched=minutes_before_now(limit)))[0] == 0
    code, lines = check(usage(fetched=minutes_before_now(limit + 1)))
    assert code == 2
    assert f"limit {limit:g}" in lines[0]


def test_over_pace_warns_but_goes():
    code, lines = check(usage(week_pct=60.0))
    assert code == 0
    assert any(line.startswith("warning") for line in lines)


@pytest.mark.parametrize(
    "doc",
    [
        usage(ok=False),
        usage(fetched="2026-01-07T11:00:00Z"),
        usage(windows=[{"id": "five_hour", "used_pct": 1}]),
        {"sources": {}},
        [],
    ],
)
def test_unknown_when_reading_is_missing_or_old(doc):
    code, lines = check(doc)
    assert code == 2
    assert lines[0].startswith("unknown")


def test_main_meter_reads_usage_file(tmp_path, capsys):
    (tmp_path / "usage.json").write_text(json.dumps(usage()) + "\n", encoding="utf-8")
    assert tool.main(["meter", "--config-dir", str(tmp_path), "--now", NOW, "--planned-pct", "1"]) == 0
    assert "go" in capsys.readouterr().out


def test_main_meter_uses_the_default_stop_line_and_age_limit(tmp_path, capsys):
    path = tmp_path / "usage.json"
    path.write_text(json.dumps(usage(week_pct=92.0)) + "\n", encoding="utf-8")
    base = ["meter", "--config-dir", str(tmp_path), "--now", NOW]
    assert tool.main(base + ["--planned-pct", "1"]) == 0
    assert tool.main(base + ["--planned-pct", "1.5"]) == 1
    assert "stop line 93%" in capsys.readouterr().out
    old = minutes_before_now(tool.DEFAULT_MAX_AGE_MINUTES + 1)
    path.write_text(json.dumps(usage(week_pct=10.0, fetched=old)) + "\n", encoding="utf-8")
    assert tool.main(base) == 2
    assert "the collector has not run since" in capsys.readouterr().out


def test_main_meter_missing_file_is_unknown(tmp_path, capsys):
    assert tool.main(["meter", "--config-dir", str(tmp_path)]) == 2
    assert "usage.json not found" in capsys.readouterr().err


def write_config(tmp_path, doc):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_register_adds_a_path_entry_and_keeps_the_rest(tmp_path, capsys):
    path = write_config(tmp_path, {"key": "invented-key", "timeline": {"days": 21}})
    assert tool.main(["register", "--config-dir", str(tmp_path), "--name", "  Sample   run ", "--path", "D:/example/streams"]) == 0
    config = json.loads(path.read_text(encoding="utf-8"))
    assert config["key"] == "invented-key"
    assert config["timeline"]["days"] == 21
    assert config["timeline"]["experiments"] == [{"name": "Sample run", "path": "D:/example/streams"}]
    assert "invented-key" not in capsys.readouterr().out


def test_register_wsl_entry_and_is_idempotent(tmp_path, capsys):
    path = write_config(tmp_path, {"timeline": {}})
    args = ["register", "--config-dir", str(tmp_path), "--name", "A", "--wsl", "~/example/streams"]
    assert tool.main(args) == 0
    assert tool.main(args) == 0
    assert "already registered" in capsys.readouterr().out
    assert json.loads(path.read_text(encoding="utf-8"))["timeline"]["experiments"] == [{"name": "A", "wsl": "~/example/streams"}]


def test_register_refuses_a_name_with_another_folder(tmp_path, capsys):
    write_config(tmp_path, {"timeline": {"experiments": [{"name": "A", "path": "D:/one"}]}})
    assert tool.main(["register", "--config-dir", str(tmp_path), "--name", "A", "--path", "D:/two"]) == 1
    assert "another folder" in capsys.readouterr().err


def test_register_refuses_when_timeline_is_off(tmp_path, capsys):
    path = write_config(tmp_path, {"key": "invented-key"})
    before = path.read_text(encoding="utf-8")
    assert tool.main(["register", "--config-dir", str(tmp_path), "--name", "A", "--path", "D:/x"]) == 1
    assert path.read_text(encoding="utf-8") == before
    assert "timeline" in capsys.readouterr().err


def test_register_reads_a_file_with_a_byte_order_mark(tmp_path):
    (tmp_path / "config.json").write_bytes(b"\xef\xbb\xbf" + json.dumps({"timeline": {}}).encode())
    assert tool.main(["register", "--config-dir", str(tmp_path), "--name", "A", "--path", "D:/x"]) == 0


def test_register_needs_exactly_one_folder_kind(tmp_path):
    write_config(tmp_path, {"timeline": {}})
    with pytest.raises(SystemExit):
        tool.main(["register", "--config-dir", str(tmp_path), "--name", "A"])
    with pytest.raises(SystemExit):
        tool.main(["register", "--config-dir", str(tmp_path), "--name", "A", "--path", "x", "--wsl", "y"])
