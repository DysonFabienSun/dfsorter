# Agent Instructions

## Tools and Environment

- Use PowerShell 7 (`pwsh`) for shell commands.
- Use `uv` to manage Python environments and dependencies and to run Python commands.

## Plans
- Multi-step work comes as `plans/NNN-topic.md`, indexed in `plans/README.md` (standard: DFDesign `standards/plans.md`). When executing a plan: read it fully, follow its Decisions and step order, work on a `plan/NNN-topic` branch with one commit per step where practical, tick each step as it lands, and record baseline, results, deviations and follow-ups under `## Execution notes`. Set Status to `review` when done.
- Stop and ask when a step conflicts with the code or a Decision looks wrong. Do not expand scope; record follow-ups instead.
- Reusable approaches from the other DF projects are indexed in `D:/1. Workflow/2. Resources (for Projects)/DFS/DFDesign/standards/patterns.md`; adapt those before inventing new ones.

## Scratch and Test Artifacts

- Put throwaway scripts, probes, logs, screenshots and fixtures under `.scratch/YYYY-MM-DD-topic/` (git-ignored). The owner prunes `.scratch/`.
- Promote a check to `tests/` only when it guards behavior likely to regress.
- `cache/` belongs to the application, packaging scripts and the tests that already write there (`cache/verification/`, `cache/test-videos/`). Do not put ad-hoc files in `cache/`, `build/`, `data/` or the repository root.

## Minimal Relevant Testing

- For each feature or edit, run only the smallest set of tests directly relevant to the changed behavior. Prefer individual test cases or narrowly selected parametrizations over entire test files or suites.
- Do not run the full suite by default, including before commits or amendments. Broaden testing only when a failure or concrete dependency impact requires it, or when the user explicitly requests it.
- Once relevant checks pass, do not repeat them unless subsequent code changes affect their results. Scope lint and other checks to changed files where supported.
- Pytest uses offscreen Qt by default. Run native-window cases explicitly with `uv run pytest --desktop -m desktop` and narrow the selection to the relevant cases.
- Documentation-only or instruction-only edits require diff review, not runtime tests.
- Run UI tests only in Dark mode unless explicitly instructed otherwise; select only Dark-mode cases from theme-parametrized tests because functional behavior is generally shared across themes.

## Portable ZIP Builds

- Never generate `build/DFSorter-Windows-x64.zip` on this device, including for tagged releases. The release CI/CD workflow builds the ZIP and creates the release draft when a version tag is pushed.
- Maintain release game defaults in `configs/shipped/`, separate from editable preferences in `configs/games/`. Sync selected game changes explicitly before release. Always ship `configs/tips/` as tip defaults.
- The programmer also uses DFSorter and keeps personal game settings in `configs/games/`. When shipping configuration changes, copy only games changed within the current task's scope into `configs/shipped/`. Do not synchronize unrelated game configs or overwrite their personal differences; for example, the active Escape from Tarkov config contains a personal `mp5sd` setup.

## Version Tag Commits

- Keep every `Prepare vX.Y.Z release` commit standalone: it may change only the version in `pyproject.toml` and the corresponding `uv.lock` update. Commit features, fixes, tests, specifications, documentation, and release workflow changes separately before preparing the version.
- Verify the preparation commit contains only those version files before creating the matching `vX.Y.Z` tag. Point the tag at that preparation commit.

## Live Builds

- Run `packaging/build-live.ps1` only when the owner asks. After pushing an approved version tag, ask “Build live DFSorter vX.Y.Z now?” and build only on a yes.
- Never rebuild after ordinary commits or plan work. Use `-Force` only at the owner's request.

## Application-Wide Style and Font Consistency

- Treat visual consistency across all pages, panes, dialogs, and control states as a requirement for every UI change. Equivalent content and controls must use the same typography and styling unless the user explicitly requests a difference or the canonical specification defines one.
- Before styling a component, inspect its existing counterpart and shared theme. Reuse typography, colors, spacing, dimensions, alignment, borders, and interaction states from `src/dfsorter/theme.py` and shared widgets rather than inventing page-specific variants.
- Match font family, size, weight, and color by semantic role. Working titles and game-code prefixes must match the Editing pane wherever they represent the same content, including rich-text spans and filename fallbacks. Check both widget fonts and embedded rich-text styles; matching only one is insufficient.
- Prefer shared style helpers and theme tokens. Avoid local stylesheets, hard-coded font sizes, or duplicated formatting rules that make equivalent components diverge. Put necessary reusable styling in the shared theme or component.
- Keep related labels, inputs, buttons, and icons aligned using shared layout rows and columns. Do not calculate fixed input widths from layout size hints before Qt has completed sizing. Preserve intentional spacing and alignment when windows resize or display scaling changes.
- Verify affected components against their counterparts, including relevant enabled, disabled, hover, selection, and empty states. Use the smallest relevant checks; distinguish window resizing from display scaling when assessing layout.
- Do not turn a focused UI task into an unsolicited application-wide redesign. Preserve existing approved styling and flag unrelated inconsistencies for separate work.

## Application Language

- Describe all application features and behavior in an impersonal manner. Do not address the user with "you", "your", or related second-person forms in labels, descriptions, tooltips, dialogs, help text, or status/error messages.
- Refer directly to recordings, files, folders, drafts, and application state; for example, use "original files" instead of "your original files" and "folders no longer tracked" instead of "folders you stopped tracking".

## Localization
- English UI text uses American spelling (catalog, canceled, canceling, color). Internal names, files and settings keys keep their current spelling.
- zh-CN follows the dfs-localization DFS rules and defaults, overridden by this glossary (owner, 2026-12-15, Q30–Q40):
  - clip → 片段; video file → 视频; Review Queue (formerly Session) → 审阅队列; a review in progress → 审阅 (Start review 开始审阅, End review 结束审阅, current review 当前审阅)
  - Full verdicts Pending / Keep / Discard → 待定 / 保留 / 舍弃; Lite Unsorted / ★ Keep / Delete later → 未整理 / ★ 保留 / 稍后删除
  - library and catalog → 片库; catalog entry/record → 片库条目; capture folder → 录制文件夹
  - Share → 分享; Output Jobs → 输出任务; Export (project copy) → 导出; project → 项目
  - working title → 暂定标题; mainline → 主标题; game code → 游戏代号
  - no-game state (Uncategorized / Unassigned / No game) → 未分类; the folder option "No game" → 不指定游戏
  - In / Out → 入点 / 出点; range → 范围; unavailable → 不可用; Recycle Bin → 回收站
  - verdict → 结论; review mode / input mode → 审阅模式 / 输入模式; command bar → 命令栏; description (after `--`) → 描述
  - Export readiness Ready / Pending / Blocked / Skipped → 可导出 / 待定 / 无法导出 / 已跳过; Available / Assigned → 候选列表 / 已加入列表
  - collection destination → 收集目标; Auto on / off → 自动收集: 开 / 关
  - clip metadata (fields, mainline, tag, rating) → 标注; file/media metadata → 元数据
  - FULL / LITE mode names stay in English in both languages.
  - Command syntax stays ASCII (`agent:`, `R1`–`R5`, `[TAG]`, `--`, `kill:>=4`, key names, `[A]`/`[S]`/`[R]`).
  - Chips, buttons and counts use half-width `()` and `:` next to numbers and Latin; sentences keep full-width punctuation.
- Translations are written by Claude in `i18n/dfsorter_zh_CN.ts`; Codex wraps strings and maintains the plumbing.

## Icon Assets

- The main Lucide icon library is `node_modules/lucide-static/icons` relative to this repository. Search it when choosing icons; available choices are not limited to the existing application assets.
- Copy only icons actually used by the application into `resources/icons`, retaining the icon license. Do not copy, bundle, or preload the entire library into the app.
- Keep runtime icon loading on demand through the existing `icon()` helper in `src/dfsorter/widgets.py`.

## Specification and Clarification

- Follow `specs/dfsorter-specs-clean.md` for all project work.
- Read and follow [UI Layout Guide](specs/ui-layout-guide.md) when adding or reviewing UI features. It owns reusable layout, typography, colors and visual states; main specs own functional behavior and page-specific constraints.
- `specs/legacy/` is archival only. Do not refer to it for implementation guidance or requirements.
- Ask the user about questions, required clarifications, or technical issues rather than silently making decisions that depart from the specification.
- When the user requests a new feature, first investigate the relevant code, specifications, tests, existing interaction patterns, persistence model, and edge cases so that discoverable facts are resolved from the repository.
- After that investigation, identify every material ambiguity and design choice that cannot be resolved from repository evidence. Ask the user explicit questions, written in question form, before implementation. Include a concrete recommendation and meaningful alternatives when tradeoffs exist.
- Continue clarifying until the feature's intended behavior, scope, interactions, persistence, failure and cancellation behavior, and acceptance criteria are decision-complete. Do not silently choose consequential product behavior merely to begin implementation sooner.

## Git
- Check `git status` before starting and before committing. Do not commit, revert or stash changes you did not make; report them.
- Small single-purpose commits with imperative subjects. No AI attribution trailers.
- Plans land on `main` as one squash commit when the owner accepts; the plan branch keeps the step, review and fix history and is not deleted. Plan-approval and `Prepare vX.Y.Z release` commits stay on `main`. Direct tasks: one commit per independent change, with fix-ups folded in (DFDesign `standards/git.md` → Branches and squash merges). Existing history stays as it is.
- Do not push, tag, force-push or rewrite history unless asked.

## Premise Checking
- Before non-trivial changes, verify the user's diagnosis, proposed solution and description of the code against the repository. Point out when the behavior already exists. When evidence contradicts the premise or the direction is unsound, say so with concrete reasoning and a better option, distinguishing what the code does, what the user believes and what you recommend; then follow the user's final decision.
