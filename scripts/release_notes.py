#!/usr/bin/env python
"""从 CHANGELOG.md 提取指定版本的发布说明。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def extract(text: str, version: str) -> str | None:
    normalized = version.removeprefix("v")
    pattern = re.compile(
        rf"^## \[{re.escape(normalized)}\][^\n]*\n(.*?)(?=^## \[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    if match is None:
        return None
    heading = match.group(0).splitlines()[0]
    body = match.group(1).strip()
    return f"{heading}\n\n{body}\n" if body else f"{heading}\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从 CHANGELOG.md 提取发布说明")
    parser.add_argument("version", help="版本号，如 0.2.0b1 或 v0.2.0b1")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)

    path = args.root / "CHANGELOG.md"
    notes = extract(path.read_text(encoding="utf-8"), args.version)
    if notes is None:
        print(f"[err] CHANGELOG 缺少版本小节: {args.version}", file=sys.stderr)
        return 1
    print(notes, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
