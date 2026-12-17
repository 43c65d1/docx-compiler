# 版本与发布

## 版本源

版本号以 `pyproject.toml` 的 `[project] version` 为唯一真源：

- `uv.lock` 里 `docx-compiler` 条目的 `version` 必须同步；
- `src/docxc/cli.py` 的 `VERSION` 兜底常量必须同步；
- 三处一致性由 `tests/meta/test_release.py` 与 `scripts/release_check.py` 检查。

机械同步统一使用：

```bash
python scripts/bump_version.py X.Y.Z
python scripts/bump_version.py X.Y.Z --check
```

脚本只改 `pyproject.toml` / `uv.lock` 项目条目 / `cli.VERSION` / README / LIMITATIONS /
protocol；不改 `CHANGELOG`、tag 或 git 历史。

## 版本判定

版本由**一次发布窗口的变更集**推导，不对应单个提交：

| 变更集最高级别 | 0.x | ≥1.0 |
|---|---|---|
| breaking（`feat!` / `BREAKING CHANGE`） | minor | major |
| feat | minor | minor |
| fix / perf | patch | patch |
| 仅 docs/chore/test/ci | 不发布 | 不发布 |

多个合并只升一次，取最高级别；预发布用 `bN`（如 `0.2.0b1`），正式版去掉后缀。

## Tag 规范

- 只从 `main` 打；annotated tag（`git tag -a`）；
- 命名 `vX.Y.Z` / `vX.Y.ZbN`，与版本一一对应；
- 一个版本一个 tag；已发布 tag **只增不改**，不移动、不重打。

## 发布步骤

1. 汇总 `main` 最近 tag 到 `dev` 的变更集，确定版本级别；
2. 在 `dev` 完成 `CHANGELOG` 定版：把 `[Unreleased]` 改为 `[版本] - 日期`，
   并新开空的 `[Unreleased]`；
3. 运行 `python scripts/bump_version.py <版本>`（同步 pyproject / uv.lock / cli.VERSION / 文档），提交 `chore(release): vX`；
4. 合并 `dev` 到 `main`（`--ff-only` 优先）；
5. 在 `main` 打 annotated tag：
   `git tag -a vX -m "DOCX Compiler vX"`；
6. 推送 `main` 与 tag；用 `python scripts/release_check.py --tag vX` 复核；
7. Release workflow 通过后确认 PyPI 项目页出现新版本并完成安装冒烟；首次发布前按下一节配置。

## PyPI 发布（Trusted Publishing）

`.github/workflows/release.yml` 在版本校验、测试、构建成功后发布 PyPI，使用 OIDC
Trusted Publishing，不使用 API token。

首次发布前需要在 PyPI 的项目发布设置中添加 Pending Publisher，并在 GitHub
仓库创建 environment：

- PyPI 项目名：`docx-compiler`
- GitHub Owner / Repository：`43c65d1` / `docx-compiler`
- Workflow：`release.yml`
- Environment：`pypi`

PyPI 与 GitHub 两边的仓库、工作流名、环境名必须一致；改动时要同步。

workflow 把只含 wheel / sdist 的 `.tmp/pypi` 交给
`pypa/gh-action-pypi-publish`；GitHub Release 资产仍从 `.tmp/release` 上传。
`skip-existing: true` 只用于工作流重跑；同一版本上传 PyPI 后不能覆盖，需要发新版本。

## Tag 保护

在 GitHub 仓库 Settings → Tags 添加规则保护 `v*`：禁止删除与强制更新；
tag 只由发布者在 `main` 上创建。

## 热修与回滚

- hotfix：从 `main` 拉修复分支 → patch 版本 → patch tag → back-merge 回 `dev`；
- 回滚：不改写历史，`git revert` 出问题提交，按 patch 发新版本；
- 已发布 tag 不移动；确需重打时视为破坏性操作，单独评审。

## 自检

```bash
python scripts/release_check.py --tag v0.2.0b1
```

检查项：三处版本一致、`CHANGELOG` 有对应小节、当前在 `main`、工作区干净、
tag 命名/注解/指向 HEAD/属于 main 历史。开发中只查版本与 CHANGELOG 时可省略 `--tag`。

## 发布产物

```bash
uv build --out-dir .tmp/pypi
mkdir -p .tmp/release
cp .tmp/pypi/* .tmp/release/
python scripts/release_notes.py vX > .tmp/release/RELEASE_NOTES.md
bash scripts/package.sh .tmp/release
(cd .tmp/release && sha256sum * > SHA256SUMS)
```

- `.tmp/pypi`：只含 wheel / sdist，用于 PyPI；
- wheel / sdist：`docx_compiler-<version>*`；
- 源码包：`docx-compiler-<version>-src.tar.gz` / `.zip`；
- 校验和：`SHA256SUMS`（PowerShell 用 `Get-FileHash` 校验）；
- wheel 必须核对：`Name: docx-compiler`、`Version`、`License-Expression: MIT`、
  `docxc = docxc.cli:main`，且包含 `LICENSE`。

## 发布说明

```bash
python scripts/release_notes.py vX
```

只提取 `CHANGELOG` 中 `## [X]` 小节，遇到下一个版本标题即停；缺小节退出码 1。
发布说明直接作为 GitHub Release 正文，不另写一套。

## 发布渠道

- **首选 GitHub Release**：附 wheel、sdist、源码包、`SHA256SUMS` 与发布说明；
- **PyPI 可选**：发行名 `docx-compiler`（当前可用，发布前再确认），需要 token；
  不把 `.venv`、缓存、本机路径打进任何产物；
- 版本号、tag、CHANGELOG、发布说明四者必须一致。

## 自动发布

`.github/workflows/release.yml` **只在推送 `v*` tag 时触发**；`ci.yml` 只跑分支与 PR，
tag 推送不会额外触发 CI。分支与 PR 不会构建发布物。tag 必须落在 `main`：workflow 从 `main`
检出并校验 tag 指向 HEAD。

- 预发布 tag（`vX.Y.ZbN`）自动标记 GitHub prerelease；
- 预览分支构建不要打正式 tag：手动触发 `.github/workflows/preview.yml`（`workflow_dispatch`，
  默认 `develop`），只上传 wheel/sdist/源码包与 `SHA256SUMS` 为 Actions artifact，
  不创建 Release；也可本地 `uv build` / `scripts/package.sh`，避免占用发布 workflow；
- 发布 workflow 在 Python 3.12 上跑全量测试与 `release_check`，构建 wheel/sdist/源码包、
  生成 `SHA256SUMS` 与发布说明，再创建 GitHub Release；Python 3.11 由分支/PR CI 覆盖。

## 发布检查清单

- [ ] `python scripts/release_check.py --tag vX` 通过；
- [ ] `python scripts/release_notes.py vX` 输出非空且覆盖变更集；
- [ ] wheel / sdist / 源码包已生成，文件名版本正确；
- [ ] wheel 元数据与 `docxc` 入口正确，包含 `LICENSE`；
- [ ] 源码包含 `LICENSE` / `THIRD_PARTY.md` / `tests/schemas/NOTICE.md`，
  不含缓存与构建产物；
- [ ] `SHA256SUMS` 可校验；
- [ ] GitHub Release 正文与 tag 一致；
- [ ] 发布后 `git describe --tags` 指向 `vX`，`main` 与 tag 一致。

## 回滚与撤回

- 不删除已发布 tag；Release 标为 draft / 撤回附件，按 patch 版本重新发布；
- 产物错误时保留旧 Release，补发新 patch 并在发布说明中标注；
- 已发布 tag 不移动，确需重打按破坏性操作单独评审。

## 历史例外

- `v0.1` 是早期命名，保留不动；后续一律 `vX.Y.Z`。
- `history/fine-grained` 是非发布 tag，不参与版本判定。
- `v0.2.0b1` 的 tag 早于 `CHANGELOG` 定版；已推送，按「只增不改」保留。
