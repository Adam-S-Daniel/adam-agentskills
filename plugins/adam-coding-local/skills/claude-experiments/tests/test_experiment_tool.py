"""Exercise the meter check and registration against invented temporary folders."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "experiment_tool.py"
_spec = importlib.util.spec_from_file_location("experiment_tool", SCRIPT)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

NOW = "2026-01-07T12:00:00Z"  # 3.5 days before the weekly reset in usage(): the even pace is 50%


def usage(week_pct=40.0, fetched="2026-01-07T11:55:00Z", ok=True, five=10.0, windows=None):
    doc = windows or [
        {"id": "five_hour", "used_pct": five, "resets_at": "2026-01-07T15:00:00Z", "period_seconds": 18000},
        {"id": "seven_day", "used_pct": week_pct, "resets_at": "2026-01-11T00:00:00Z", "period_seconds": 604800},
    ]
    return {"sources": {"claude": {"ok": ok, "fetched_at": fetched, "windows": doc}}}


def check(doc, planned=0.0, stop_at=90.0, max_age=15.0):
    return tool.meter_report(doc, tool.parse_time(NOW), planned, stop_at, max_age)


def test_go_under_pace():
    code, lines = check(usage(week_pct=40.0), planned=5.0)
    assert code == 0
    assert lines[-1] == "go"
    assert "weekly meter: 40.0% used" in lines
    assert any("under by" in line for line in lines)


def test_stop_when_plan_passes_the_line():
    code, lines = check(usage(week_pct=85.0), planned=6.0)
    assert code == 1
    assert lines[-1].startswith("stop")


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
