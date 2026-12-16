"""``check --fix``：修正路径、缺省 alt 与空题注。

路径类共同点是**修正后解析到同一个已存在文件、渲染结果不变**：

- 分隔符：``pics\a.png`` → ``pics/a.png``（Windows 写法在 Linux / CI 上找不到文件）；
- 冗余：``./pics/a.png``、``pics//a.png`` → ``pics/a.png``；
- 大小写：``Pics/Photo.PNG`` → 磁盘上的 ``pics/photo.png``（逐段按目录项做大小写不敏感匹配，
  只有确实对得上才改，对不上就不猜）。

内容类只做确定性填充，不替用户编语义：``[[img:...]]`` 没有 ``alt=`` 时补文件名
（``alt=""`` 明确表示装饰图，保留）；带 ``#id`` 的 ``caption`` / ``table`` 空题注
填 ``（待补充）``。已有 alt、非空题注、正文、标题编号、样式名、引用标签、未知语言与
未闭合标记不动。找不到文件的路径不改：工具不替用户猜一个不存在的位置。

主输入与 include 目标由 ``check --fix`` 分别按各自目录处理。
"""

from __future__ import annotations

import codecs
import re
from dataclasses import dataclass
from pathlib import Path

from .encoding import decode_text

__all__ = ["PathFix", "apply_fixes", "normalize_path", "plan_fixes"]

#: ``[[img:路径 属性...]]`` / ``[[include:路径]]``；路径以空白或 ``]]`` 结束
_MARKER = re.compile(r"\[\[(img|include):([^\s\]]+)([^\]]*)\]\]")

#: 空题注统一填这个占位文案；固定字符串便于用户搜索。
_CAPTION_PLACEHOLDER = "（待补充）"

#: 有协议的地址与绝对路径不动（工具只认相对项目路径）
_URL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


@dataclass(frozen=True)
class PathFix:
    """一处待写回的修正。"""

    file: Path
    line: int
    before: str
    after: str
    reason: str


def plan_fixes(source: Path, *, base_dir: Path | None = None) -> tuple[list[PathFix], str | None]:
    """扫描源文本，返回 ``(修正项, 修正后的全文)``。

    没有修正时全文为 ``None``（调用方据此避免无谓写盘）。围栏代码与行内代码里的
    ``[[img:...]]`` 是示例，不碰。
    """
    text = decode_text(source.read_bytes(), path=str(source))
    base = base_dir if base_dir is not None else source.parent
    lines = text.splitlines(keepends=True)
    lines, caption_fixes = _plan_caption_fixes(lines, source)
    lines, path_fixes = _plan_path_fixes(lines, base, source)
    lines, alt_fixes = _plan_alt_fixes(lines, base, source)
    fixes = caption_fixes + path_fixes + alt_fixes
    if not fixes:
        return [], None
    return fixes, "".join(lines)


def apply_fixes(source: Path, *, base_dir: Path | None = None) -> list[PathFix]:
    """把能证明安全的修正写回文件（保留 BOM 与换行风格）；返回实际应用的修正。"""
    fixes, text = plan_fixes(source, base_dir=base_dir)
    if not fixes or text is None:
        return []
    bom = source.read_bytes().startswith(codecs.BOM_UTF8)
    data = text.encode("utf-8")
    source.write_bytes(codecs.BOM_UTF8 + data if bom else data)
    return fixes


def normalize_path(raw: str, base: Path) -> tuple[str, str] | None:
    """规范化一个相对路径：返回 ``(新路径, 原因)``；返回 ``None`` 表示不动。

    只有「改完确实指向一个存在的文件」才返回——找不到文件时不猜。
    """
    if _URL.match(raw) or raw.startswith(("data:", "/", "\\")):
        return None
    if _DRIVE.match(raw):
        return None
    text = raw.replace("\\", "/")
    reasons: list[str] = []
    if text != raw:
        reasons.append("分隔符")
    while text.startswith("./"):
        text = text[2:]
        reasons.append("冗余前缀")
    while "//" in text:
        text = text.replace("//", "/")
        reasons.append("冗余前缀")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts:
        return None
    repaired = _repair_case(base, parts)
    if repaired is not None and repaired != parts:
        reasons.extend(["大小写"])
        parts = repaired
    text = "/".join(parts)
    if not reasons or text == raw:
        return None
    if not (base / text).is_file():
        return None
    return text, "、".join(dict.fromkeys(reasons))


def _repair_case(base: Path, parts: list[str]) -> list[str] | None:
    """逐段按目录项做大小写不敏感匹配；返回磁盘上的真实名字，对不上返回 ``None``。"""
    current = base
    result: list[str] = []
    for part in parts:
        if part == "..":
            result.append(part)
            current = current / part
            continue
        match: str | None = None
        if current.is_dir():
            try:
                entries = sorted(current.iterdir())
            except OSError:
                entries = []
            for entry in entries:
                if entry.name == part:
                    match = part
                    break
                if match is None and entry.name.lower() == part.lower():
                    match = entry.name
        if match is None:
            return None
        result.append(match)
        current = current / match
    return result


def _mask_inline_code(line: str) -> str:
    """把反引号内的字符换成空格（等长），让正则只命中正文里的标记。"""
    masked = list(line)
    inside = False
    for index, char in enumerate(line):
        if char == "`":
            inside = not inside
            continue
        if inside:
            masked[index] = " "
    return "".join(masked)


def _plan_caption_fixes(lines: list[str], source: Path) -> tuple[list[str], list[PathFix]]:
    """给空的 labeled ``caption`` / ``table`` 块填固定占位文案；保留换行与缩进。"""
    fixes: list[PathFix] = []
    out: list[str] = []
    in_fence = False
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            out.append(line)
            index += 1
            continue
        if in_fence:
            out.append(line)
            index += 1
            continue
        directive = _directive(line)
        if (
            directive is None
            or directive[0] != "begin"
            or directive[1] not in ("caption", "table")
            or ("#" not in directive[2] and "id=" not in directive[2])
        ):
            out.append(line)
            index += 1
            continue
        name = directive[1]
        end = index + 1
        depth = 1
        while end < len(lines):
            inner = _directive(lines[end])
            if inner is not None and inner[1] == name:
                if inner[0] == "begin":
                    depth += 1
                else:
                    depth -= 1
                    if depth == 0:
                        break
            end += 1
        if end >= len(lines):
            out.append(line)
            index += 1
            continue
        body = lines[index + 1 : end]
        if any(part.strip() for part in body):
            out.extend(lines[index : end + 1])
            index = end + 1
            continue
        eol = _line_ending(line) or _line_ending(lines[end]) or "\n"
        indent = line[: len(line) - len(line.lstrip())]
        out.append(line)
        out.append(indent + _CAPTION_PLACEHOLDER + eol)
        out.extend(body[1:])
        out.append(lines[end])
        fixes.append(
            PathFix(
                file=source,
                line=index + 1,
                before="（空）",
                after=_CAPTION_PLACEHOLDER,
                reason="空题注",
            )
        )
        index = end + 1
    return out, fixes


def _plan_path_fixes(lines: list[str], base: Path, source: Path) -> tuple[list[str], list[PathFix]]:
    """修正指向同一文件的路径；行数与输入一致。"""
    fixes: list[PathFix] = []
    out: list[str] = []
    in_fence = False
    for number, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        masked = _mask_inline_code(line)
        pieces: list[str] = []
        last = 0
        for match in _MARKER.finditer(masked):
            raw = match.group(2)
            planned = normalize_path(raw, base)
            if planned is None:
                continue
            new_path, reason = planned
            start = match.start(2)
            pieces.append(line[last:start])
            pieces.append(new_path)
            last = start + len(raw)
            fixes.append(
                PathFix(file=source, line=number, before=raw, after=new_path, reason=reason)
            )
        if pieces:
            pieces.append(line[last:])
            out.append("".join(pieces))
        else:
            out.append(line)
    return out, fixes


def _plan_alt_fixes(lines: list[str], base: Path, source: Path) -> tuple[list[str], list[PathFix]]:
    """给没有 ``alt=`` 的 ``[[img:...]]`` 补文件名；显式 ``alt=""`` 保留为装饰图。"""
    fixes: list[PathFix] = []
    out: list[str] = []
    in_fence = False
    for number, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        masked = _mask_inline_code(line)
        pieces: list[str] = []
        last = 0
        for match in _MARKER.finditer(masked):
            if match.group(1) != "img":
                continue
            src = match.group(2)
            attrs = match.group(3)
            if any(part.partition("=")[0] == "alt" for part in attrs.split()):
                continue
            if not _local_image(src, base):
                continue
            stem = Path(src).stem
            if not stem or any(char.isspace() for char in stem):
                continue
            insert_at = match.end() - 2
            separator = "" if attrs.endswith((" ", "\t")) else " "
            pieces.append(line[last:insert_at])
            pieces.append(f"{separator}alt={stem}")
            last = insert_at
            fixes.append(
                PathFix(
                    file=source,
                    line=number,
                    before="（空）",
                    after=stem,
                    reason="缺省 alt",
                )
            )
        if pieces:
            pieces.append(line[last:])
            out.append("".join(pieces))
        else:
            out.append(line)
    return out, fixes


def _local_image(src: str, base: Path) -> bool:
    if _URL.match(src) or _DRIVE.match(src) or src.startswith(("/", "\\")):
        return False
    try:
        return (base / src.replace("\\", "/")).is_file()
    except OSError:
        return False


def _directive(line: str) -> tuple[str, str, str] | None:
    """独占一行的 ``\\begin{name attrs}`` / ``\\end{name}`` → (kind, name, attrs)。"""
    text = line.strip()
    backslash = chr(92)
    for kind in ("begin", "end"):
        prefix = backslash + kind + "{"
        if text.startswith(prefix) and text.endswith("}"):
            inner = text[len(prefix) : -1]
            parts = inner.split(None, 1)
            if not parts:
                return None
            return kind, parts[0], parts[1] if len(parts) > 1 else ""
    return None


def _line_ending(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    if line.endswith("\n"):
        return "\n"
    if line.endswith("\r"):
        return "\r"
    return ""
