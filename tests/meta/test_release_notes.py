"""发布说明提取：只取目标版本，遇到下一个版本标题即停。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "release_notes.py"
CHANGELOG = """# Changelog

## [Unreleased]

- 未发布。

## [0.2.0b1] - 2026-12-11

- 更名 DOCX Compiler。
- 新增协议文档。

## [0.1.0] - 2026-10-10

- 初始版本。
"""


def _run(root: Path, version: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), version, "--root", str(root)],
        text=True,
        capture_output=True,
        check=False,
    )


def test_extracts_only_requested_section(tmp_path: Path) -> None:
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    result = _run(tmp_path, "0.2.0b1")
    assert result.returncode == 0
    assert "## [0.2.0b1] - 2026-12-11" in result.stdout
    assert "更名 DOCX Compiler" in result.stdout
    assert "初始版本" not in result.stdout


def test_accepts_v_prefix(tmp_path: Path) -> None:
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    assert _run(tmp_path, "v0.1.0").stdout.startswith("## [0.1.0]")


def test_missing_version_fails(tmp_path: Path) -> None:
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    result = _run(tmp_path, "9.9.9")
    assert result.returncode == 1
    assert "缺少版本小节" in result.stderr
