# org-commit-digest-action

GitHub Composite Action：扫描 GitHub **org 全仓**或**单个 repo**，汇总时间窗内指定分支上的 **commits** 与 **tags**，写出 `digest.md`（Markdown 纯文本正文）与配套的 `digest.html`；可选上传 Artifact 或通过 [action-notify-email](https://github.com/workers-world/action-notify-email) 同时发送 **text + HTML** 邮件。

## 快速使用

### Org 扫描 + 发信

```yaml
- uses: workers-world/org-commit-digest-action@v1
  env:
    # Org Secret TOKEN_READ_ORG_COMMIT：PAT 需 repo + read:org，或 fine-grained 对目标 org 全部仓 Contents+Metadata Read
    GH_TOKEN: ${{ secrets.TOKEN_READ_ORG_COMMIT }}
    NOTIFY_WORKER_URL: ${{ vars.NOTIFY_WORKER_URL }}
    NOTIFY_AUTH_TOKEN: ${{ secrets.NOTIFY_GHA_TOKEN }}
  with:
    org: my-org
    exclude-file: exclude.txt
    timezone: Asia/Shanghai
    notify: true
```

### 单仓、仅落盘

```yaml
- uses: workers-world/org-commit-digest-action@v1
  env:
    GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
  with:
    repo: my-org/my-worker
    notify: false
    verbose: true
```

## 范围

| 调用方式 | 行为 |
|----------|------|
| `org: my-org` | 扫描 org 下全部 repo，减去 exclude |
| `repo: owner/name` | 只扫该仓 |
| `org` + 短名 `repo` | 只扫 `org/repo` |
| 两者皆空 | 失败 |

`exclude-file` / `exclude` **仅在 org 模式**生效。

## Inputs

| 名称 | 默认 | 说明 |
|------|------|------|
| `org` / `repo` | | 扫描范围 |
| `branch` | `master` | 列出 commits 的分支；该分支被改名（如 `master`→`dev_00_01_00`）时自动用新名，不存在则回退到仓库默认分支 |
| `include-merges` | `false` | 是否在 Commits 里列出 merge commit（≥2 个 parent）；默认不列，减少 `Merge pull request` 噪音 |
| `noise-filter` | `true` | 过滤可忽略的自动化噪声（action pin、SDK/lockfile bot、空 release 推广等）；`false` 时输出完整列表 |
| `timezone` | `UTC` | IANA 时区，用于 `since`/`until` 墙钟 |
| `since` | 见下 | `YYYY-MM-DD` 或无偏移 ISO；与 `until` 同时为空时：scheduled 跑为上一完整 Mon–Mon 周；本地/workflow_dispatch 为当周周一 |
| `until` | 见下 | 同上；与 `since` 同时为空时：scheduled 为当周一 00:00；否则为今天 00:00。非 scheduled 时若 `until` 晚于今天则截到 today（与 Trend 轴一致） |
| `exclude-file` | | 每行一个 repo 短名，`#` 注释 |
| `exclude` | | 逗号分隔短名 |
| `out` | `digest.md` | 有活动时写出 Markdown 正文；同目录生成 `.html`（如 `digest.html`）与 `.csv`（如 `digest.csv`） |
| `history-dir` | `out` 所在目录 | 存放按周归档的 `{until}.digest-meta.json`（WoW KPI 与 sparkline 读历史）；见下 |
| `verbose` | `false` | 写入 step summary（公开自跑请保持 false） |
| `notify` | `true` | 有活动时内嵌发信 |
| `notify-to` | | 覆盖 notify-worker `DEFAULT_TO` |
| `fail-on-notify-error` | `true` | |
| `upload-artifact` | `false` | 有活动时上传 digest |

## Outputs

| 名称 | 说明 |
|------|------|
| `digest-file` | markdown 路径；无活动为空 |
| `subject` | 建议邮件标题 |
| `repo-count` | 扫描 repo 数（exclude 后） |
| `active-count` | 窗内有 commit 或 tag 的 repo 数 |
| `scope` | `org:NAME` 或 `repo:owner/name` |

## 邮件模板

有活动时生成的 digest 结构：

1. **Summary（邮件/HTML 顶部，分层）**：一句 **TL;DR**；时间窗与 org KPI（有活动 repo 数、保留 commit/tag 数、tags；`noise-filter: true` 时含 org **Noise%** 与规则命中摘要 R1/R4/…）。若 `history-dir` 中存在同 `scope` 的上一周 meta，KPI 行显示 **↑/↓ Δ% vs last week**；Markdown 另附 ASCII sparkline，HTML 内嵌 SVG 迷你趋势图（kept commits / active repos，最多 8 周）。**Commit types (kept)**：conventional-commit 类型计数（feat/fix/chore/ci/docs/release/other）；HTML 为堆叠条图 + 图例，Markdown 仍为内联汇总。**Cross-repo themes**：跨仓相同 subject 的 fan-out 折叠为一行（见下）。**Top repositories**：默认 Top 8；Markdown 为 `Repo | Commits | Tags | Noise%` 表，HTML 为横向条形图（commit 数，有 tag 时在右侧标注 `· N tags`），**不与图表重复的 Repo/Type 汇总表**；其余以「+N more repos」提示。**Highlights**：tag/release 与未折叠的 notable commits。**Full detail**（Markdown 内）：完整 Summary 表（含 Noise%）+ 下方按 repo 明细；HTML 邮件正文仅 Summary 层，不含逐仓 commit 列表。
2. **Fan-out fold**：≥2 个 repo 出现「同一主题」commit 时，Summary 里合并为一行（主题 + repo 数 + commit 数，单作者时附作者）。匹配前先规范化 subject：去掉 conventional-commit 前缀、`WW-N` issue 键、全角括号内的仓内限定语（如 `（sch1 试点）`）、末尾 `(#PR)`，折叠空白并小写；**保留** ASCII 括号内的语义（如 `(zizmor secrets-inherit)`），避免无关 CI 主题被并在一起。逐仓完整列表仍在 **Full detail** / CSV 中。
3. **按 repo 明细**（Markdown **Full detail** 之后）：`Commits` 在前、`Tags` 在后；每行短 SHA、单行 subject（过长截断）、作者、按 `timezone` 格式化的日期。
4. **发信**：`notify: true` 时 `body-file` 使用 Markdown 文件作纯文本 fallback，`html-file` 指向同次扫描生成的 HTML 文件（路径见 meta 的 `digest-html-file`，默认与 `out` 同主名、`.html` 后缀）；**另附** `commit-digest.csv`（路径见 `digest-csv-file`，默认与 `out` 同主名、`.csv` 后缀），列含窗口、repo、 type（commit|tag）、sha、name/subject、author、date，**行数与过滤后明细一致**（不受 fan-out 折叠影响）。大 HTML/CSV 不经 `GITHUB_OUTPUT` 内联，避免 `Argument list too long` 与日志泄露正文。`verbose: false` 时日志仍只打印 `digest written: ...`。

### 噪声过滤（`noise-filter`，默认开启）

对 **digest.md / digest.html / digest.csv** 使用同一套规则（first match wins），Summary 计数与明细一致。关闭：`noise-filter: false` 可恢复未过滤的完整 dump。

| 规则 | 典型模式 |
|------|----------|
| R1 | `chore(ci): bump worker-actions … actions/v*`、模板 pin 对齐 |
| R2 | Cloudflare npm / `compatibility_date` 自动 bump |
| R3 | `chore(deps): bump framework_sdk_*` |
| R4 | 仅改 lockfile（含 bot 刷新 package-lock） |
| R5 | dependabot/renovate、窄依赖 bump |
| R6 | `ci: retrigger` |
| R7 | qodana / `.gitignore` 等工具配置 |
| R8 | 仅改 `wrangler.toml/json(c)` 的 trivial app config |
| R9 | `align RELEASE_BRANCH with current dev line` |
| R10 | `release: dev_* → master` 空提交、仅 package/lock/.github、或与同仓窗口内其它提交文件重复 |
| T1 | 浮动主版本 tag（`v1`、`prefix/v2`）；保留 `v1.2.3`、`actions/v0.2.12` |

**保留（不确定时 KEEP）**：WW-45 Issues 扇出、zizmor secrets-inherit、Smart Placement、带真实 src 的 release、人工 CVE 修复、sch1 证据 bot、文档类 deployment 更新等。

R4/R8/R10 会调用 GitHub **commit files** API（与 digest 相同 `GH_TOKEN`），单次 run 内缓存；文件列表不可用时 **fail-open（保留）**，避免误删业务提交。

`verbose: true` 时 stderr 打印各规则忽略条数（不含 subject）；`verbose: false` 时仅一行 dropped 总数，避免公开日志泄露提交标题。

### 周环比与 history-dir

每次 run（含**空窗**）会：

1. 在 action 根目录写 `.digest-meta.json`（含 **`kpi`**：`active-repos`、`kept-commits`、`tags`、`noise-pct`）。
2. 在 **`history-dir`** 写入两份归档（便于 flat 与 batch 布局共存）：
   - **`{until}.digest-meta.json`**（例如 `2026-10-06.digest-meta.json`）
   - **`weeks/{since}_{until}/.digest-meta.json`**（与历史重建 batch 一致，见 `INDEX.md`）

**发现历史**：在 `history-dir` 下递归查找 `*.digest-meta.json` 与 `weeks/*/.digest-meta.json`（跳过 `history-dir` 根上的 scratch `.digest-meta.json`）。同 `scope`、同 `window` 去重后按结束日排序。

**WoW 对齐**：与 Mon–Mon 链一致——取 **`window` 结束日 == 本次 `since`** 的快照作为「上周」（不是简单取最新文件）。例如本次 `2026-09-28..2026-10-06` 对比 `2026-09-21..2026-09-28`。

**薄 meta 回填**：旧归档仅有 `active-count` / `digest-csv-file` 时，从同目录 **`digest.csv`** 统计 kept commits/tags（与 CSV 附件一致）；空窗周 `active-repos=0` 仍进入 sparkline 序列。

Workflow 跨 run 保留历史：checkout 或下载 artifact 到例如 `digest-history/`，设置 `history-dir: digest-history`（`out` 仍可写当前周 `digest.md`）。

## 空窗行为

时间窗内 **无 commit 且无 tag**：job **success**，log 一行 `no activity in window ...`；**不写** digest、**不发信**、**不上传** artifact；`active-count=0`。

## 排障

- 某仓 commits 列表失败（非空仓 409）：日志只打印 `warn: commit listing failed for N/M repos`（不含仓名，公开日志安全）；`verbose: true` 时才打印仓名与错误。
- **全部**仓 commits 列表失败：job 失败，不会发只有 Tags 的邮件。

## 时区与 since/until

- `YYYY-MM-DD` → 该时区当天 `00:00:00`
- 无偏移 ISO → 按 `timezone` 解释
- 带 `Z` 或 `±offset` → **以字符串偏移为准**，忽略 `timezone`
- **默认窗**：GitHub `schedule` 触发且 `since`/`until` 皆空 → 上一完整 Mon–Mon（`until` = 运行日所在周的周一）。本地或 `workflow_dispatch` 且皆空 → 当周周一至 today。Preview 若手动设 `until` 为下一周一，非 scheduled 运行会截到 today，Summary **Window** 与 HTML **Trend** 末刻度共用同一 `until` 日期。

实现使用 Python `zoneinfo`；请求 GitHub API 前转为 UTC。

## 环境变量

| 名称 | 说明 |
|------|------|
| `GH_TOKEN` / `GITHUB_TOKEN` | 传给 action 的 env；`gh` CLI 使用。Org 扫描请在 workflow 里设 `GH_TOKEN: ${{ secrets.TOKEN_READ_ORG_COMMIT }}`（PAT：`repo` + `read:org`，或 fine-grained 全仓 Contents+Metadata Read）。单仓可用 `GITHUB_TOKEN` |
| `TOKEN_READ_ORG_COMMIT` | **Org Secret 名**（非 action 直接读取）；weekly digest / org 扫描用其值注入 `GH_TOKEN` |
| `NOTIFY_WORKER_URL` | `notify: true` 时必填（Org Variable） |
| `NOTIFY_AUTH_TOKEN` | 与 notify-worker `NOTIFY_GHA_TOKEN` 同值 |

## 本仓自跑

### Commit / tag 周报

[`.github/workflows/weekly-commit-digest.yml`](.github/workflows/weekly-commit-digest.yml)：

- cron `0 0 * * MON`（周一 08:00 上海）
- `uses: ./`，`org: workers-world`，`exclude-file: exclude.txt`，`history-dir: digest-history`
- 仓库内 [`digest-history/`](digest-history/) 预置约 96 周 slim `.digest-meta.json`（WoW / sparkline 读历史）；每次周一跑完 digest 后 workflow 将 `digest-history/` 中**新增或更新的 meta** 提交回 `dev_00_01_00`（需 Org Secret `GHA_TOKEN` 或 `WORKERS_WORLD_GHA_TOKEN`），下一周 run checkout 同一目录即可拿到「上一周」KPI。
- Secrets：`TOKEN_READ_ORG_COMMIT`（org 读 PAT，注入 `GH_TOKEN`）、`NOTIFY_GHA_TOKEN`；history 回写：`GHA_TOKEN` / `WORKERS_WORLD_GHA_TOKEN`

### Issue 进度周报（独立邮件）

[`.github/workflows/weekly-issue-digest.yml`](.github/workflows/weekly-issue-digest.yml) + [`issue_digest.py`](issue_digest.py)：

- cron `0 1 * * MON`（周一 09:00 上海，错开 commit 周报）+ `workflow_dispatch`（可选手动 `since`/`until`）
- 口径：窗内 **completed**（`not_planned` 单列「关闭但没做」）、**本周新建仍 open**、**上周快照未完成且仍 open（结转）**
- 邮件：标题 `[issue-digest] {since}→{until}`；正文仅 KPI 简介；明细附件 `issue-digest.csv`（列含 window/bucket/repo/number/title/html_url/…）
- 快照：`digest-history/weeks/{since}_{until}/issues.json` + `issues.md` + `issues.csv`；结转读 `until == 本周 since` 的上一周；跑完同样提交回 `dev_00_01_00`
- 复用同一套 `TOKEN_READ_ORG_COMMIT` / `NOTIFY_*` / `exclude.txt`；**不**改 composite `action.yml`（commit digest 与 Issue 周报分轨）
- 建议：合入后先 **Actions → Weekly issue digest → Run workflow** 跑一周期核对结转，再依赖周一 cron

## 本地调试

```bash
export GH_TOKEN=...
export INPUT_ORG=workers-world
export INPUT_REPO=orchestrator-worker  # 或留空扫 org
export INPUT_TIMEZONE=Asia/Shanghai
export INPUT_VERBOSE=true
./digest.sh
cat digest.md .digest-meta.json

# Issue 进度周报（org Search；需能访问 api.github.com）
export INPUT_HISTORY_DIR=digest-history
export INPUT_OUT=issues.md
python3 issue_digest.py
cat issues.md .issue-digest-meta.json

python3 -m unittest discover -s tests -v
```

## 发布

版本权威 = [package.json](package.json) `version`（对齐 `framework_sdk_worker` / `worker-actions` / `ww` 语义）：

1. **人工开 Release PR**（`dev_*` → `master`），在 PR 里**本地 bump** `package.json` `version`；Validate 在 PR 上把关——含**发版闸**：触及产品文件但未 bump 会 fail
2. 合入 `master` 后，[`tag-release.yml`](.github/workflows/tag-release.yml) 读 version 打 annotated `v*` tag；**未 bump**（该版本 tag 已存在）则跳过
3. tag push → [`gh-release-on-tag.yml`](.github/workflows/gh-release-on-tag.yml) → GitHub Release 页

应急通道：Actions → **Promote to master** → `workflow_dispatch` 指明 `release_branch`（旧的 push dev 自动 promote 已收掉）。

消费方引用时 pin 精确 `v*` tag（如 `@v1.0.0`）；**勿**手工 `git tag -f` 维护浮动 major tag（旧 `git tag -f v1` 用法已废弃，防误改/攻陷无感知漂移）。须 Org Secret `GHA_TOKEN`（或 `WORKERS_WORLD_GHA_TOKEN`）供 promote 建/合 PR。
