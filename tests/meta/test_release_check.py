"""发布检查脚本：版本 / CHANGELOG / tag 一致性。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "release_check.py"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


def _repo(
    tmp_path: Path,
    *,
    version: str = "0.1.0",
    lock_version: str | None = None,
    changelog: bool = True,
    tag: str | None = "v0.1.0",
    annotated: bool = True,
) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "docx-compiler"\nversion = "{version}"\n', encoding="utf-8"
    )
    (tmp_path / "uv.lock").write_text(
        f'[[package]]\nname = "docx-compiler"\nversion = "{lock_version or version}"\n',
        encoding="utf-8",
    )
    cli = tmp_path / "src" / "docxc"
    cli.mkdir(parents=True)
    (cli / "cli.py").write_text(f'VERSION = "{version}"\n', encoding="utf-8")
    changelog_text = "# Changelog\n\n"
    if changelog:
        changelog_text += "## [0.1.0] - 2026-01-01\n\n- 初始版本\n"
    (tmp_path / "CHANGELOG.md").write_text(changelog_text, encoding="utf-8")

    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "initial")
    if tag:
        if annotated:
            _git(tmp_path, "tag", "-a", tag, "-m", tag)
        else:
            _git(tmp_path, "tag", tag)
    return tmp_path


def _run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_valid_release_passes(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path), "--tag", "v0.1.0")
    assert result.returncode == 0, result.stderr
    assert "OK: docx-compiler 0.1.0" in result.stdout


def test_version_mismatch_fails(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path, lock_version="0.2.0"), "--tag", "v0.1.0")
    assert result.returncode == 1
    assert "uv.lock" in result.stderr


def test_lightweight_tag_fails(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path, annotated=False), "--tag", "v0.1.0")
    assert result.returncode == 1
    assert "annotated" in result.stderr


def test_missing_changelog_section_fails(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path, changelog=False), "--tag", "v0.1.0")
    assert result.returncode == 1
    assert "CHANGELOG" in result.stderr


def test_dirty_tree_fails_unless_allowed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "dirty.txt").write_text("x", encoding="utf-8")
    assert _run(root, "--tag", "v0.1.0").returncode == 1
    assert _run(root, "--tag", "v0.1.0", "--allow-dirty").returncode == 0


def test_tag_must_match_version(tmp_path: Path) -> None:
    result = _run(_repo(tmp_path, tag="v0.2.0"), "--tag", "v0.2.0")
    assert result.returncode == 1
    assert "不匹配" in result.stderr
