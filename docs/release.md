# 版本与发布

## 版本源

版本号以 `pyproject.toml` 的 `[project] version` 为唯一真源：

- `uv.lock` 里 `docx-compiler` 条目的 `version` 必须同步；
- `src/docxc/cli.py` 的 `VERSION` 兜底常量必须同步；
- 三处一致性由 `tests/meta/test_release.py` 与 `scripts/release_check.py` 检查。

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
3. 升 `pyproject` / `uv.lock` / `cli.VERSION`，提交 `chore(release): vX`；
4. 合并 `dev` 到 `main`（`--ff-only` 优先）；
5. 在 `main` 打 annotated tag：
   `git tag -a vX -m "DOCX Compiler vX"`；
6. 推送 `main` 与 tag；用 `python scripts/release_check.py --tag vX` 复核。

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

## 历史例外

- `v0.1` 是早期命名，保留不动；后续一律 `vX.Y.Z`。
- `history/fine-grained` 是非发布 tag，不参与版本判定。
- `v0.2.0b1` 的 tag 早于 `CHANGELOG` 定版；已推送，按「只增不改」保留。
