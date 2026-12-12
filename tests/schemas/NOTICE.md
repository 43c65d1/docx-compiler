# 随附 OOXML schema 的许可与归属

`ecma-376/*.xsd` 取自 ECMA-376 / ISO/IEC 29500（Office Open XML）的
WordprocessingML schema，经 [python-openxml/python-docx](https://github.com/python-openxml/python-docx)
仓库的 `ref/xsd/` 获取。

## ECMA-376 / ISO/IEC 29500

- 版权：© Ecma International；ISO/IEC 29500 由 ISO/IEC 与 Ecma International 共同发布。
- 标准与条款：<https://ecma-international.org/publications-and-standards/standards/ecma-376/>
- 用途：仅用于本项目的离线 schema 校验（`tests/render/test_ooxml_schema.py`），
  不参与运行时逻辑。
- 修改：`wml.xsd` / `shared-math.xsd` 各注入一条 XML 命名空间 import；
  `xml.xsd` 为本项目按 W3C 命名空间写的最小实现；其余文件未修改。
- 这些文件保留其原始版权与许可；本项目的 MIT 许可不覆盖它们。

## W3C XML namespace

- `xml.xsd` 依据 <https://www.w3.org/2001/xml.xsd> 编写（最小子集）。
- W3C Software and Document Notice：<https://www.w3.org/copyright/software-license-2023/>
- 仅包含 `xml:lang` / `xml:space` / `xml:base` / `xml:id`，供离线校验使用。

## 分发

`tests/schemas/` 随源码仓库和 `scripts/package.sh` 的源码包分发；wheel 不包含
`tests/`。再次分发这些 schema 时，请保留本声明及相应许可链接；具体条款以
ECMA / W3C 官方发布为准。
