"""切换项目版本号（pyproject / uv.lock / cli / 文档）。

只改机械重复的位置，不修改 CHANGELOG、tag、git 历史。
用法：

    python scripts/bump_version.py 1.1.0
    python scripts/bump_version.py 1.1.0 --check
"""

from __future__ import annotations

import argparse
import codecs
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:b\d+)?$")
TICK = chr(96)


@dataclass(frozen=True)
class Planned:
    path: Path
    before: str
    after: str
    bom: bool


class BumpError(Exception):
    """版本位置缺失或内容不符合预期。"""


def _read(path: Path) -> tuple[str, bool]:
    data = path.read_bytes()
    return data.decode("utf-8-sig"), data.startswith(codecs.BOM_UTF8)


def _write(path: Path, text: str, *, bom: bool) -> None:
    data = text.encode("utf-8")
    path.write_bytes(codecs.BOM_UTF8 + data if bom else data)


def _sub(text: str, pattern: str, repl: str, *, count: int = 1) -> tuple[str, int]:
    return re.subn(pattern, repl, text, count=count, flags=re.MULTILINE)


def _need(count: int, path: Path, what: str) -> None:
    if count != 1:
        raise BumpError(f"{path}: 找不到预期的 {what}")


def _current_version(root: Path) -> str:
    path = root / "pyproject.toml"
    text, _ = _read(path)
    match = re.search(r'(?m)^version = "([^"]+)"', text)
    if match is None:
        raise BumpError(f"{path}: 找不到 [project] version")
    return match.group(1)


def _replace_readme_version(text: str, version: str) -> tuple[str, int]:
    pattern = r"(\*\*当前状态：[^\n]*?" + TICK + r")([^" + TICK + r"]+)(" + TICK + r")"
    new, count = re.subn(
        pattern,
        lambda m: m.group(1) + version + m.group(3),
        text,
        count=1,
        flags=re.MULTILINE,
    )
    status = "预览版" if re.search(r"b\d+$", version) else "稳定版"
    new, _ = re.subn(
        r"(\*\*当前状态：)(稳定版|预览版|测试版)( )",
        lambda m: m.group(1) + status + m.group(3),
        new,
        count=1,
        flags=re.MULTILINE,
    )
    return new, count


def _planned(root: Path, version: str) -> list[Planned]:
    pyproject = root / "pyproject.toml"
    uv_lock = root / "uv.lock"
    cli = root / "src" / "docxc" / "cli.py"
    readme = root / "README.md"
    limitations = root / "LIMITATIONS.md"
    protocol = root / "docs" / "protocol.md"
    files = [pyproject, uv_lock, cli, readme, limitations, protocol]
    missing = [str(path) for path in files if not path.is_file()]
    if missing:
        raise BumpError("缺少文件: " + ", ".join(missing))

    planned: list[Planned] = []

    def add(path: Path, text: str, new: str, bom: bool) -> None:
        planned.append(Planned(path=path, before=text, after=new, bom=bom))

    text, bom = _read(pyproject)
    new, count = _sub(text, r'(?m)^version = "([^"]+)"', f'version = "{version}"')
    _need(count, pyproject, "version 行")
    add(pyproject, text, new, bom)

    text, bom = _read(uv_lock)
    new, count = _sub(
        text,
        r'(?s)(\[\[package\]\]\r?\nname = "docx-compiler"\r?\nversion = ")([^"]+)(")',
        lambda m: m.group(1) + version + m.group(3),
    )
    _need(count, uv_lock, "docx-compiler 包条目")
    add(uv_lock, text, new, bom)

    text, bom = _read(cli)
    new, count = _sub(text, r'(?m)^VERSION = "([^"]+)"', f'VERSION = "{version}"')
    _need(count, cli, "VERSION 常量")
    add(cli, text, new, bom)

    text, bom = _read(readme)
    new, count = _replace_readme_version(text, version)
    _need(count, readme, "当前状态行")
    add(readme, text, new, bom)

    text, bom = _read(limitations)
    new, count = _sub(
        text,
        r"(?m)^(# 已知限制清单（)([^）]+)(）)",
        lambda m: m.group(1) + version + m.group(3),
    )
    _need(count, limitations, "标题版本")
    new2, count = _sub(
        new,
        r"(?m)^(\| 版本 \| )([^；]+)(；)",
        lambda m: m.group(1) + version + m.group(3),
    )
    _need(count, limitations, "版本表格行")
    add(limitations, text, new2, bom)

    text, bom = _read(protocol)
    new, count = _sub(
        text,
        r"(?m)^(> 状态：[^\n]*?当前版本 " + TICK + r")([^" + TICK + r"]+)(" + TICK + r")",
        lambda m: m.group(1) + version + m.group(3),
    )
    _need(count, protocol, "当前版本声明")
    add(protocol, text, new, bom)

    return planned


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="切换项目版本号（不改 CHANGELOG、tag 或 git 历史）",
    )
    parser.add_argument("version", nargs="?", help="目标版本，例如 1.1.0 或 1.1.0b1")
    parser.add_argument("--root", type=Path, default=ROOT, help="仓库根目录（测试用）")
    parser.add_argument("--check", action="store_true", help="只检查，不写文件")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"错误: 根目录不存在: {root}", file=sys.stderr)
        return 1
    try:
        version = args.version or _current_version(root)
        if VERSION_RE.fullmatch(version) is None:
            raise BumpError(f"版本 {version!r} 不符合 X.Y.Z 或 X.Y.ZbN")
        planned = _planned(root, version)
    except (BumpError, FileNotFoundError, UnicodeDecodeError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1

    changed = [item for item in planned if item.before != item.after]
    if args.check:
        if not changed:
            print(f"OK: 版本位置均为 {version}")
            return 0
        for item in changed:
            print(f"版本不一致: {item.path.relative_to(root)}")
        return 1

    for item in changed:
        _write(item.path, item.after, bom=item.bom)
        print(f"已更新 {item.path.relative_to(root)}")
    if not changed:
        print(f"已是版本 {version}，无变化")
    else:
        print(f"版本已切换为 {version}（CHANGELOG / tag 需另行处理）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
