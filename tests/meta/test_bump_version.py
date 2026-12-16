"""版本切换脚本：机械更新、校验与失败时不产生半截写入。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "bump_version.py"


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "docx-compiler"\nversion = "1.0.2"\n\n'
        '[tool.mypy]\npython_version = "3.12"\n',
        encoding="utf-8",
    )
    (tmp_path / "uv.lock").write_text(
        '[[package]]\nname = "docx-compiler"\nversion = "1.0.2"\n'
        'source = { editable = "." }\n\n'
        '[[package]]\nname = "other"\nversion = "9.9.9"\n',
        encoding="utf-8",
    )
    cli = tmp_path / "src" / "docxc"
    cli.mkdir(parents=True)
    (cli / "cli.py").write_text('VERSION = "1.0.2"\nCONFIG_VERSION = "0.1"\n', encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "> **当前状态：稳定版 `1.0.2`**（测试）\n", encoding="utf-8"
    )
    (tmp_path / "LIMITATIONS.md").write_text(
        "# 已知限制清单（1.0.2）\n\n| 项 | 现状 |\n|---|---|\n"
        "| 版本 | 1.0.2；接口与 config 按协议 |\n",
        encoding="utf-8",
    )
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "protocol.md").write_text(
        "> 状态：1.0.0 起生效。当前版本 `1.0.2`；本文承诺自 1.0.0 起生效。\n",
        encoding="utf-8",
    )
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [1.0.2] - 2026-01-01\n\n- 旧版本\n",
        encoding="utf-8",
    )
    return tmp_path


def _run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_bump_updates_mechanical_versions_only(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    before_changelog = (root / "CHANGELOG.md").read_bytes()

    result = _run(root, "1.1.0")
    assert result.returncode == 0, result.stderr

    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "1.1.0"' in pyproject
    assert 'python_version = "3.12"' in pyproject
    lock = (root / "uv.lock").read_text(encoding="utf-8")
    assert 'name = "docx-compiler"\nversion = "1.1.0"' in lock
    assert 'name = "other"\nversion = "9.9.9"' in lock
    cli = (root / "src" / "docxc" / "cli.py").read_text(encoding="utf-8")
    assert 'VERSION = "1.1.0"' in cli
    assert 'CONFIG_VERSION = "0.1"' in cli
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "当前状态：稳定版 `1.1.0`" in readme
    limitations = (root / "LIMITATIONS.md").read_text(encoding="utf-8")
    assert "# 已知限制清单（1.1.0）" in limitations
    assert "| 版本 | 1.1.0；" in limitations
    protocol = (root / "docs" / "protocol.md").read_text(encoding="utf-8")
    assert "当前版本 `1.1.0`" in protocol
    assert "1.0.0 起生效" in protocol
    assert (root / "CHANGELOG.md").read_bytes() == before_changelog


def test_bump_prerelease_marks_readme_preview(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert _run(root, "1.1.0b1").returncode == 0
    assert "当前状态：预览版 `1.1.0b1`" in (root / "README.md").read_text(encoding="utf-8")


def test_check_detects_mismatch_without_writing(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    before = (root / "pyproject.toml").read_bytes()
    result = _run(root, "1.1.0", "--check")
    assert result.returncode == 1
    assert "版本不一致" in result.stdout
    assert (root / "pyproject.toml").read_bytes() == before


def test_check_passes_after_bump(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert _run(root, "1.1.0").returncode == 0
    result = _run(root, "1.1.0", "--check")
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout


def test_invalid_version_is_rejected(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    before = (root / "pyproject.toml").read_bytes()
    result = _run(root, "1.1")
    assert result.returncode == 1
    assert "不符合" in result.stderr
    assert (root / "pyproject.toml").read_bytes() == before


def test_missing_file_does_not_partially_write(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "LIMITATIONS.md").unlink()
    before = (root / "pyproject.toml").read_bytes()
    result = _run(root, "1.1.0")
    assert result.returncode == 1
    assert "缺少文件" in result.stderr
    assert (root / "pyproject.toml").read_bytes() == before
