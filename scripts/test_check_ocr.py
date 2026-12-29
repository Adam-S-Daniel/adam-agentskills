"""check_ocr.py without pypdf stops with an install hint and installs nothing."""

import os
import re
import subprocess
import sys
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[1]
    / "plugins" / "adam-non-coding-local" / "skills" / "pdf-ocr-audit"
)
SCRIPT = SKILL_DIR / "scripts" / "check_ocr.py"
SKILL_MD = SKILL_DIR / "SKILL.md"
_PIN = re.compile(r"pip install --user pypdf==(\d+(?:\.\d+)+)")


def test_missing_pypdf_exits_2_and_runs_no_pip(tmp_path: Path) -> None:
    # Stubs that shadow any installed copies: pypdf cannot be imported, and
    # `python -m pip` only leaves a marker.
    (tmp_path / "pypdf.py").write_text(
        "raise ImportError('pypdf hidden by test')\n", encoding="utf-8")
    pip = tmp_path / "pip"
    pip.mkdir()
    (pip / "__init__.py").write_text("", encoding="utf-8")
    (pip / "__main__.py").write_text(
        "from pathlib import Path\n"
        "Path(__file__).with_name('ran').write_text('ran', encoding='utf-8')\n",
        encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)}, timeout=60, check=False,
    )

    assert not (pip / "ran").exists(), "the script ran pip"
    assert proc.returncode == 2, proc.stderr
    assert _PIN.search(proc.stderr), proc.stderr
    assert proc.stdout == ""


def test_hint_pins_the_version_skill_md_gives() -> None:
    hint = set(_PIN.findall(SCRIPT.read_text(encoding="utf-8")))
    documented = set(_PIN.findall(SKILL_MD.read_text(encoding="utf-8")))

    assert len(documented) == 1
    assert hint == documented
