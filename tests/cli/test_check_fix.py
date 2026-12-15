"""`docxc check --fix``：修路径、缺省 alt 与空题注。

覆盖：分隔符 / ``./`` 前缀 / 重复分隔符 / 大小写 / include 路径、缺省 alt、空题注；
不修：缺图、已有 alt（含装饰图 ``alt=""``）、非空题注、代码块里的示例、绝对路径。
另外验证 BOM 与换行不被改写。
"""

from __future__ import annotations

import codecs
import shutil
from pathlib import Path

import pytest

from docxc.cli import main

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
CONFIG = 'config_version = "0.1"\n'


def _project(tmp_path: Path, body: str) -> tuple[Path, Path]:
    config = tmp_path / "config.toml"
    config.write_text(CONFIG, encoding="utf-8")
    source = tmp_path / "content.md"
    source.write_text(body, encoding="utf-8")
    (tmp_path / "pics").mkdir()
    shutil.copy(FIXTURES / "pics" / "photo.png", tmp_path / "pics" / "photo.png")
    return source, config


def _run(source: Path, config: Path, *extra: str) -> int:
    return main(["check", str(source), "-c", str(config), *extra])


def test_fix_backslash_separator(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, config = _project(tmp_path, "# 标题\n\n[[img:pics\\photo.png alt=photo]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png alt=photo]]" in source.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert "已修正" in out
    assert "pics/photo.png" in out


def test_fix_dot_prefix(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:./pics/photo.png]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png alt=photo]]" in source.read_text(encoding="utf-8")


def test_fix_duplicate_separator(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:pics//photo.png]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png alt=photo]]" in source.read_text(encoding="utf-8")


def test_fix_case_mismatch(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:PICS/Photo.PNG]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png alt=photo]]" in source.read_text(encoding="utf-8")


def test_fix_include_path(tmp_path: Path) -> None:
    parts = tmp_path / "parts"
    parts.mkdir()
    (parts / "intro.md").write_text("片段。\n", encoding="utf-8")
    source, config = _project(tmp_path, "# 标题\n\n[[include:parts\\intro.md]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[include:parts/intro.md]]" in source.read_text(encoding="utf-8")


def test_already_clean_is_not_rewritten(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:pics/photo.png alt=photo]]\n")
    before = source.read_bytes()
    assert _run(source, config, "--fix") == 0
    assert source.read_bytes() == before


def test_missing_image_is_not_guessed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, config = _project(tmp_path, "[[img:missing\\photo.png]]\n")
    before = source.read_text(encoding="utf-8")
    assert _run(source, config, "--fix") == 1
    assert source.read_text(encoding="utf-8") == before
    assert "图片不存在" in capsys.readouterr().err


def test_fenced_code_example_is_untouched(tmp_path: Path) -> None:
    body = "```\n[[img:pics\\photo.png alt=photo]]\n```\n\n[[img:pics/photo.png alt=photo]]\n"
    source, config = _project(tmp_path, body)
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics\\photo.png alt=photo]]" in source.read_text(encoding="utf-8")


def test_crlf_is_preserved(tmp_path: Path) -> None:
    body = "[[img:pics\\photo.png alt=photo]]\r\n"
    source, config = _project(tmp_path, "placeholder\n")
    source.write_bytes(body.encode("utf-8"))
    assert _run(source, config, "--fix") == 0
    data = source.read_bytes()
    assert b"[[img:pics/photo.png alt=photo]]\r\n" in data
    assert b"\n" not in data.replace(b"\r\n", b"")


def test_lf_is_preserved(tmp_path: Path) -> None:
    """LF 文件不会因为写回被改成 CRLF。"""
    source, config = _project(tmp_path, "placeholder\n")
    source.write_bytes(b"[[img:pics\\photo.png alt=photo]]\n")
    assert _run(source, config, "--fix") == 0
    assert source.read_bytes() == b"[[img:pics/photo.png alt=photo]]\n"


def test_mixed_endings_are_preserved(tmp_path: Path) -> None:
    """混合换行按行保留：CRLF 仍是 CRLF，LF 仍是 LF。"""
    source, config = _project(tmp_path, "placeholder\n")
    source.write_bytes("标题\r\n\r\n[[img:pics\\photo.png alt=photo]]\n".encode())
    assert _run(source, config, "--fix") == 0
    expected = "标题\r\n\r\n[[img:pics/photo.png alt=photo]]\n".encode()
    assert source.read_bytes() == expected


def test_missing_trailing_newline_is_preserved(tmp_path: Path) -> None:
    """末尾没有换行时，写回也不补。"""
    source, config = _project(tmp_path, "placeholder\n")
    source.write_bytes(b"[[img:pics\\photo.png alt=photo]]")
    assert _run(source, config, "--fix") == 0
    assert source.read_bytes() == b"[[img:pics/photo.png alt=photo]]"


def test_bom_is_preserved(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "placeholder\n")
    source.write_bytes(codecs.BOM_UTF8 + b"[[img:pics\\photo.png alt=photo]]\n")
    assert _run(source, config, "--fix") == 0
    data = source.read_bytes()
    assert data.startswith(codecs.BOM_UTF8)
    assert b"pics/photo.png" in data


def test_fix_conflicts_with_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, config = _project(tmp_path, "[[img:pics/photo.png alt=photo]]\n")
    assert _run(source, config, "--fix", "--json") == 2
    assert "--fix" in capsys.readouterr().err


def test_fix_include_target_file(tmp_path: Path) -> None:
    """include 目标文件里的路径同样要修：每个文件按自己所在目录解析。"""
    parts = tmp_path / "parts"
    (parts / "pics").mkdir(parents=True)
    shutil.copy(FIXTURES / "pics" / "photo.png", parts / "pics" / "photo.png")
    intro = parts / "intro.md"
    intro.write_text("[[img:pics\\photo.png alt=photo]]\n", encoding="utf-8")
    source, config = _project(tmp_path, "[[include:parts\\intro.md]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[include:parts/intro.md]]" in source.read_text(encoding="utf-8")
    assert "[[img:pics/photo.png alt=photo]]" in intro.read_text(encoding="utf-8")


def test_clean_include_is_not_rewritten(tmp_path: Path) -> None:
    parts = tmp_path / "parts"
    parts.mkdir()
    intro = parts / "intro.md"
    intro.write_text("片段。\n", encoding="utf-8")
    before = intro.read_bytes()
    source, config = _project(tmp_path, "[[include:parts/intro.md]]\n")
    assert _run(source, config, "--fix") == 0
    assert intro.read_bytes() == before


def test_missing_image_in_include_is_not_guessed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parts = tmp_path / "parts"
    parts.mkdir()
    intro = parts / "intro.md"
    original = "[[img:missing\\photo.png]]\n"
    intro.write_text(original, encoding="utf-8")
    source, config = _project(tmp_path, "[[include:parts/intro.md]]\n")
    assert _run(source, config, "--fix") == 1
    assert intro.read_text(encoding="utf-8") == original
    assert "图片不存在" in capsys.readouterr().err


def test_broken_include_keeps_main_fix(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """include 打不开时：主文件里能证明的修正照常写回，错误由正常校验报出（退出码 2）。"""
    body = "[[include:parts\\missing.md]]\n\n[[img:pics\\photo.png alt=photo]]\n"
    source, config = _project(tmp_path, body)
    assert _run(source, config, "--fix") == 2
    text = source.read_text(encoding="utf-8")
    assert "[[img:pics/photo.png alt=photo]]" in text
    assert "[[include:parts\\missing.md]]" in text  # 目标不存在：不猜
    assert "include 文件不存在" in capsys.readouterr().err


def test_remaining_errors_still_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    body = "[[img:pics\\photo.png alt=photo]]\n\n[[img:nope.png]]\n"
    source, config = _project(tmp_path, body)
    assert _run(source, config, "--fix") == 1
    text = source.read_text(encoding="utf-8")
    assert "[[img:pics/photo.png alt=photo]]" in text
    assert "nope.png" in capsys.readouterr().err


def test_fix_missing_alt_from_filename(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:pics/photo.png]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png alt=photo]]" in source.read_text(encoding="utf-8")


def test_fix_missing_alt_preserves_other_attrs(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:pics/photo.png width=2cm]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png width=2cm alt=photo]]" in source.read_text(encoding="utf-8")


def test_fix_path_and_alt_together(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:pics\\photo.png]]\n")
    assert _run(source, config, "--fix") == 0
    assert "[[img:pics/photo.png alt=photo]]" in source.read_text(encoding="utf-8")


def test_decorative_empty_alt_is_untouched(tmp_path: Path) -> None:
    source, config = _project(tmp_path, '[[img:pics/photo.png alt=""]]\n')
    before = source.read_bytes()
    assert _run(source, config, "--fix") == 0
    assert source.read_bytes() == before


def test_missing_image_alt_is_not_guessed(tmp_path: Path) -> None:
    source, config = _project(tmp_path, "[[img:missing.png]]\n")
    before = source.read_bytes()
    assert _run(source, config, "--fix") == 1
    assert source.read_bytes() == before


def test_fix_empty_caption_inserts_placeholder(tmp_path: Path) -> None:
    body = "\\begin{caption #fig:1}\n\\end{caption}\n"
    source, config = _project(tmp_path, body)
    assert _run(source, config, "--fix") == 0
    assert "\\begin{caption #fig:1}\n（待补充）\n\\end{caption}" in source.read_text(
        encoding="utf-8"
    )


def test_fix_empty_caption_with_blank_line(tmp_path: Path) -> None:
    body = "\\begin{caption #fig:1}\n\n\\end{caption}\n"
    source, config = _project(tmp_path, body)
    assert _run(source, config, "--fix") == 0
    assert "（待补充）" in source.read_text(encoding="utf-8")


def test_fix_empty_table_caption(tmp_path: Path) -> None:
    body = "\\begin{table #tab:1}\n\\end{table}\n"
    source, config = _project(tmp_path, body)
    assert _run(source, config, "--fix") == 0
    assert "（待补充）" in source.read_text(encoding="utf-8")


def test_nonempty_caption_is_untouched(tmp_path: Path) -> None:
    body = "\\begin{caption #fig:1}\n图题\n\\end{caption}\n"
    source, config = _project(tmp_path, body)
    before = source.read_bytes()
    assert _run(source, config, "--fix") == 0
    assert source.read_bytes() == before


def test_fenced_alt_and_caption_are_untouched(tmp_path: Path) -> None:
    body = "```\n[[img:pics/photo.png]]\n\\begin{caption #fig:1}\n\\end{caption}\n```\n"
    source, config = _project(tmp_path, body)
    before = source.read_bytes()
    # 现有 \begin 预扫描不豁免围栏，会报 E4001；fixer 本身仍必须跳过围栏。
    assert _run(source, config, "--fix") == 1
    assert source.read_bytes() == before
