#!/usr/bin/env python
"""检查版本、CHANGELOG 与发布 tag 的一致性。"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(b\d+)?$")


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args], text=True, capture_output=True, check=False
    )


def _out(root: Path, *args: str) -> str:
    result = _git(root, *args)
    return result.stdout.strip() if result.returncode == 0 else ""


def _version(root: Path) -> str:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def _lock_version(root: Path) -> str:
    text = (root / "uv.lock").read_text(encoding="utf-8")
    match = re.search(r'\[\[package\]\]\nname = "docx-compiler"\nversion = "([^"]+)"', text)
    return match.group(1) if match else ""


def _cli_version(root: Path) -> str:
    text = (root / "src" / "docxc" / "cli.py").read_text(encoding="utf-8")
    match = re.search(r'^VERSION = "([^"]+)"', text, re.MULTILINE)
    return match.group(1) if match else ""


def _changelog_has(root: Path, version: str) -> bool:
    text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    return re.search(rf"^## \[{re.escape(version)}\]", text, re.MULTILINE) is not None


def check(root: Path, *, tag: str | None, allow_dirty: bool, allow_any_branch: bool) -> list[str]:
    problems: list[str] = []
    version = _version(root)
    lock = _lock_version(root)
    cli = _cli_version(root)
    if lock != version:
        problems.append(f"uv.lock 版本 {lock or '<缺失>'} != pyproject {version}")
    if cli != version:
        problems.append(f"cli.VERSION {cli or '<缺失>'} != pyproject {version}")
    if not _changelog_has(root, version):
        problems.append(f"CHANGELOG 缺少 ## [{version}] 小节")

    branch = _out(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if not allow_any_branch and branch != "main":
        problems.append(f"当前分支 {branch or '<detached>'} != main")
    if not allow_dirty and _out(root, "status", "--porcelain"):
        problems.append("工作区有未提交改动")

    if tag:
        if TAG_RE.fullmatch(tag) is None:
            problems.append(f"tag 命名 {tag!r} 不符合 vX.Y.Z / vX.Y.ZbN")
        expected = f"v{version}"
        if tag != expected:
            problems.append(f"tag {tag} 与版本 {version} 不匹配（应为 {expected}）")
        if _out(root, "rev-parse", "--verify", f"refs/tags/{tag}"):
            kind = _out(root, "cat-file", "-t", tag)
            if kind != "tag":
                problems.append(f"{tag} 是 lightweight tag；发布 tag 必须 annotated")
            target = _out(root, "rev-parse", f"{tag}^{{}}")
            head = _out(root, "rev-parse", "HEAD")
            if target != head:
                problems.append(f"{tag} 指向 {target[:8]}，不是 HEAD {head[:8]}")
            if _git(root, "merge-base", "--is-ancestor", tag, "main").returncode != 0:
                problems.append(f"{tag} 不在 main 历史上")
        else:
            problems.append(f"tag {tag} 不存在")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查版本、CHANGELOG 与发布 tag 的一致性")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--tag", help="发布 tag，如 v0.2.0b1；不传只查版本与 CHANGELOG")
    parser.add_argument("--allow-dirty", action="store_true", help="允许工作区未提交改动")
    parser.add_argument("--allow-any-branch", action="store_true", help="允许非 main 分支")
    args = parser.parse_args(argv)

    problems = check(
        args.root,
        tag=args.tag,
        allow_dirty=args.allow_dirty,
        allow_any_branch=args.allow_any_branch,
    )
    for problem in problems:
        print(f"[err] {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"OK: docx-compiler {_version(args.root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
