# Plans

Status board for this repository. One plan is `in progress` at a time. Statuses: draft, ready, in progress, review, done, dropped. Standard: DFDesign `standards/plans.md`; IDs `standards/ids.md` (P1 = plan 001, F1 = idea 1).

| ID | Plan | Status | Updated | Note |
|---|---|---|---|---|
| P1 | [Split the main Window class](001-window-split.md) | done | 2026-12-06 | R1 pass, owner accepted; Window at 1,591 lines with the compatibility facade intact |
| P2 | [Renovate the Config editor tables and helper text](002-config-editor-renovation.md) | done | 2026-12-06 | R1 pass, owner accepted; notes tracked as F5 (narrow width) and F6 (split config_editor.py) |
| P3 | [Let agents update game configs](003-agent-config-updates.md) | done | 2026-12-06 | R2 pass (R1-A fixed in 50907d8), owner accepted; pattern row tracked as F7 |
| P4 | [Render toolbar icons on demand](004-lazy-icon-rendering.md) | done | 2026-12-11 | R2 pass, owner accepted; 768 → 20 startup renders, construction 0.357 → 0.235 s, pixel-identical |
| P5 | [Live DFSorter from a tagged local build, source run as DFSorter Dev](005-dev-build-launch.md) | done | 2026-12-11 | R1 pass, owner accepted; first live build follows the next approved tag |
| P6 | [Clear start-up errors for a broken live build](006-live-build-marker-errors.md) | done | 2026-12-11 | R1 pass; accepted under the owner's approved order (fix F11, then tag v1.3.1, then ask to build) |
| P7 | [Game registry and NVIDIA recording discovery](007-game-registry-nvidia.md) | done | 2026-12-11 | R2 pass (R1-A fixed in e3a8e9c), owner accepted; notes → F6, F16–F18 |
| P8 | [Repair the failing offscreen tests and harden Windows file replacement](008-test-suite-repair.md) | done | 2026-12-11 | R1 pass, owner accepted: 38 failures resolved (root cause: no Windows fonts offscreen), 0 deleted, Windows replace retry; notes R1-A..C |
| P9 | [Map subfolders of manual capture folders to games](009-folder-game-mapping.md) | done | 2026-12-11 | R2 pass, owner accepted; R1-A and F20 fixed (d1df03d). MEDAL 23 left without a game, VAL 1 row. Follow-ups F17 and F19. |
| P10 | [Canonical game names from NVIDIA driver profiles, NVIDIA folder marker, consistent learned-game panel](010-nvidia-profiles-and-markers.md) | done | 2026-12-11 | R2 pass, owner accepted; profiles only at the immediate parent (ce6bbee), PB-style codes (1c6c1ad); MEDAL 16 of 34 filled |
| P11 | [Restore orphaned games, "No game" Home counts, aligned game identity panels](011-games-cleanup.md) | done | 2026-12-12 | R1 pass, owner accepted; orphaned names restored as learned games, No game last on Home, identity panes aligned; R1-A → F22 |
| P12 | [Lite interface mode: Home, Browse and a reduced Games page](012-lite-interface-mode.md) | done | 2026-12-12 | R1 pass, owner accepted; Lite mode with restart switch, first-run chooser, reduced Games; R1-A placeholder → P13, R1-B → F6 |
| P13 | [Lite: titles, Keep and Delete later in Browse](013-lite-browse-editing.md) | done | 2026-12-12 | R2 pass, owner accepted: success HRESULTs fixed and live-probed (a743a93), hints inside buttons (303b0af) |
| P14 | [Lite localization: American English, wrapped strings, language setting, zh-CN](014-lite-localization.md) | done | 2026-12-15 | R2 pass, owner accepted; American English, Qt translation plumbing, Language setting, 801 zh-CN strings; R1-C → F29, R2-A → F30 |
| P15 | [Docked panels on the night ground, with a matching light palette](015-docked-panels-theme.md) | done | 2026-12-12 | R4 pass, owner accepted; docked panels, header strips, ticks, caption, spacing round (S8–S10); R1-C waived, R1-D in patterns.md |
| P16 | [Lite Browse: Clip panel, folded Share bar, one title, three-way verdict](016-lite-browse-clip-share.md) | done | 2026-12-13 | R4 pass, owner accepted; Clip panel, Share bar, one title, verdict switch, title pencil (Q14–Q17); R1-B test added, R1-C in P14 |
| P17 | [Bring the D10 design to DFSorter Lite](017-lite-workspace.md) | done | 2026-12-15 | R3 pass, owner accepted; D10 Lite workspace (Slate, Geist headings, 37% splitter, soft controls, folder reflow, aligned identities); R2-B → F25 |
| P18 | [Queue-first Session pane](018-session-queue-pane.md) | done | 2026-12-15 | R3 pass, owner accepted; vertical queue stack, Games table, ranked palette, Captured filter; R3-A → F26 |
| P19 | [Full / Lite switch on the main toolbar](019-toolbar-mode-switch.md) | done | 2026-12-15 | R2 pass, owner accepted; 28 px outlined FULL / LITE switch, caps and alignment fixes (013f9c7, 8949347); R1-B → F27 |
| P20 | [Full localization: Editing, Export, Session, tips, zh-CN README](020-full-localization.md) | done | 2026-12-16 | R2 pass, owner accepted; 1,173 zh-CN strings, CJK typography, zh tips and README; R1-E waived |
| P21 | [Review Queue: rename Session and link it to Editing](021-review-queue.md) | done | 2026-12-16 | R1 pass, owner accepted; Review Queue rename, linked nav with progress rail and count; R1-A–C → F31–F33 |
| P22 | [Folder cards: collapse the grey game tail](022-folder-card-overflow.md) | done | 2026-12-16 | R1 pass, owner accepted; collapsed grey games with a +N more toggle; R1-A spec wording open |
| P23 | [Replace the status bar with a notifications bell](023-notifications-bell.md) | done | 2026-12-16 | R2 pass, owner accepted; bell replaces the status bar, damaged files named and probed once a day; R1-C waived, R1-D → F34 |
| P24 | [One dark palette: Slate on black for Full and Lite](024-one-dark-palette.md) | done | 2026-12-16 | Owner accepted without review; shared Slate-on-black dark, neutral scrollbar and NVIDIA marker; ground depth revisited in D15 |
| P25 | [Violet working area, frosted glass, game colors and one heading style](025-working-area-and-headings.md) | done | 2026-12-17 | R2 pass, owner accepted; R1-A fixed (theme switch 974 ms Full), R1-B fixed, R1-C in DFDesign; R2-A → P26 |
| P26 | [Working-area components follow the violet, and a consistent dull glass](026-working-area-components.md) | done | 2026-12-17 | R2 pass, owner accepted; violet component overlays, D19f dull glass; R1-A fixed (1160 ms Full), R1-B and R1-C waived |
| P27 | [Clean tab pacing again, and flat violet on non-clip pages](027-tab-pacing-and-flat-pages.md) | done | 2026-12-17 | R5 pass, owner accepted; glass on clip pages only and built in ~3 ms, matching covers, one library position on every tab; R1-C theme re-baseline, R5-A/B notes |
| P28 | [Dismissed notifications stay dismissed across restarts](028-persistent-dismissed-problems.md) | done | 2026-12-17 | R1 pass, owner accepted; dismissals persist in the catalog (no version bump), prune vanished files; R1-A → F35 |
| P29 | [A two-tone violet glass from the current clip](029-vibrant-corner-gradient.md) | done | 2026-12-17 | R6 pass, owner accepted; nudged main and second clip colors on a diagonal plus a glass streak (Q8), exact board parity, seed 1.2 ms |
| P30 | [Align the Editing tab label with the other navigation tabs](030-editing-tab-baseline.md) | done | 2026-12-17 | R1 pass, owner accepted; label and count centred in the contents rect, new Dark alignment test |
| P31 | [Audit fixes: library scroll, untranslated text, narrow layout, Lite filters](031-audit-fixes.md) | done | 2026-12-18 | R1 pass, owner accepted; A1–A11 and F32 fixed with capture evidence; R1-A/B notes |
| P32 | [Full fits a 1000 px window; guide and Games Fields text](032-full-1000px-and-text.md) | done | 2026-12-18 | R1 pass, owner accepted; Full minimum 955 px en / 923 px zh_CN via shared filter wrap, guide updated, Fields strings translated |
| P33 | [Localize the Games field Type choices](033-field-type-labels.md) | done | 2026-12-18 | R1 pass, owner accepted; item data holds enum/freeform, zh 预设值 / 自由文本 |
| P34 | [First run: Lite and Dark by default, a welcome window and the Lite tour](034-first-run-welcome-and-lite-tour.md) | done | 2026-12-18 | R6 pass, owner accepted (R5 preview frame, Lite "Built in" wording, thumbnail note) |
| P35 | [The Full guided tour](035-full-guided-tour.md) | done | 2026-12-18 | R3 pass, owner accepted; Full + Editing tours, closing cog step on every tour, Settings overload on Editing |
| P36 | [Space the player time readout from the volume slider](036-player-time-gap.md) | done | 2026-12-18 | R3 pass, owner accepted; 12 px gap, readout 14 px and centered |
| P37 | [A per-user Windows installer and a Start menu shortcut action](037-windows-installer.md) | done | 2026-12-18 | R3 pass, owner accepted; Inno per-user Setup.exe beside the ZIP, cog-menu shortcut action, Apps & Features version on update; CI run and walkthrough next |
| P38 | [Recorder sources: Medal folder discovery on a shared NVIDIA/Medal registry](038-recorder-sources-medal.md) | done | 2026-12-18 | R1 pass, owner accepted |
| P39 | [Lite switch, volume slider and Share polish](039-switch-volume-share-polish.md) | done | 2026-12-20 | R1 pass, owner accepted (R1-B Light handle accepted as is); first squash merge |
| P40 | [Edit game configs with an agent, made obvious](040-edit-with-agent.md) | done | 2026-12-26 | R2 pass, owner accepted; independent agent run passed; executor Claude Sonnet |
| P41 | [Batch export from a capture folder in Lite](041-batch-export.md) | done | 2026-12-26 | R2 pass, owner accepted; executor Claude Sonnet |
| P42 | [Share without black bars, or stretched to 16:9](042-share-picture.md) | done | 2026-12-28 | R4 pass, owner accepted; bars removed automatically, stretch remembered per game, one picture tag beside Share |
| P43 | [Show HDR → SDR beside Share](043-hdr-flag.md) | done | 2026-12-28 | R2 pass, owner accepted; yellow capsule beside the picture tag, both grey lines stay |

## Ideas
<!-- One line each, numbered F1, F2, … and never renumbered. When promoted, mark it "→ P<N>". -->
- F1 Remove P1 compatibility delegates and migrate tests to the page modules; split `editing.py` (1,789 lines) (P1 R1-C).
- F2 Resolved in P8: check the Config sidebar's flush edges around the selection accent, use the guide's 14 px Editing inset, and populate the Home list before checking in-place capture-time updates.
- F3 Add a "split a god-window" row to DFDesign `standards/patterns.md` (P1 R1-G).
- F4 Profile the offscreen suite once (`--durations=25`). Mark the slowest tests `desktop` or shorten their waits, where that keeps coverage. Measured 2026-12-12: 1,090 tests; every 5th of 393 `test_ui.py` cases → 79 in 314 s (median 2.9 s), so ≈26 min for test_ui alone; no widget leak between tests. Hotspots: `theme.apply_theme` ≈1 s per switch (`QApplication.setStyleSheet` plus ≈64k events through `Window.eventFilter`, `ui.py:1245`, which also slows the app's theme toggle). Data in `.scratch/2026-12-12-suite-timing/`.
- F5 Config Fields detail pane at narrow widths: hints clip and the matching-help button scrolls off-screen at 1000×700 (P2 R1-A).
- F6 Split `config_editor.py` (1,953 lines; 2,118 after P7, R1-B): move `Rows`/`ConfigTable`, the YAML menu and the learned-row/promotion plumbing into their own modules (P2 R1-B).
- F7 Add an "agent-editable configs" row to DFDesign `standards/patterns.md` (P3 R1-C).
- F8 Resolved in P8: Windows offscreen Qt now loads installed fonts, so the existing heading icon alignment check uses real glyph metrics.
- F9 Resolved in P8: explicitly apply Dark before checking the normal and disabled history icon tints.
- F10 Confirm the Shiboken `releaseOwnership` symbol lookup in `widgets._shiboken_release_ownership` works inside a frozen build (P4 R2-A).
- F11 Validate `live-build.json` (malformed file, missing `root`) and show an error instead of failing at import or opening an empty library (P5 R1-A). → P6
- F12 Report other marker read failures (for example access denied) with the start-up dialog instead of failing silently (P6 R1-A).
- F13 DFSorter Lite edition after P7: same codebase with an edition flag and a separate CI ZIP (owner: Q2a). Home + Browse only, with a plain free-text title plus game code stored in the catalogue (Q1a). Keeps Pending/Keep/Reject triage and delete rejected (Q3). Wrap strings from the start for zh-CN. Owner 2026-12-12: Q2b replaces the separate ZIP with a Settings mode in one install. → P12–P14
- F14 Auto-discover other recorders (Medal, Xbox Game Bar, AMD), starting with research into where each stores its capture path (P7 Q5a out of scope). Medal → P38; the others become registry entries after it.
- F15 → P9: per-folder subfolder → game mapping in the capture-folder dialog for manual folders (existing game / new game / no game), saved per folder. Includes a test pass of the non-NVIDIA paths (P7 Q20a). Probe at Base: MEDAL 42/96 clips without a game.
- F16 Fix pre-existing test failures: three `test_long_game_code_survives_creation_editing_and_reload` cases expect one draft field and get none; intermittent Windows access denied during atomic YAML replacement; `test_legacy_path_case_migration` (P7 Q22, R1-D). → P8
- F17 Reattach clips and folder rules when a YAML config is deleted (P7 R1-C, P9 R1-D). → P11
- F18 Add a DFDesign `standards/patterns.md` row, "Find NVIDIA App recordings and game labels offline": dfsorter `src/dfsorter/nvidia.py` plus GP `2026-12-11 ShadowPlay Folder Naming` (P7 R1-E).
- F19 Sync `specs/ui-layout-guide.md`'s capture-folder entry with the P9 mapping table and live Edit count list (P9 R1-C). → P11
- F20 Resolved in P9 and P11. Use `No game` in capture-folder dialog and Home per-folder counts (P9 R1-B, P10 R1-C).
- F21 Share the label column width between the learned-game Identity tab and the fields editor's Identity tab, so inputs don't shift when switching games (P10 R1-D). → P11
- F22 Rewrite clips, folder mappings and single-game folders when a YAML game's canonical name is renamed in the editor, or keep the old name as an alias, so no restored learned game splits off (P11 R1-A).
- F23 Split Full's Discard into not-for-export and delete-later (P13 Q19).
- F24 Sector the inside of Full pages (Editing, Export, Session, Games) into docked panels like Browse (P15 Q1a).
- F25 Pass the window palette to `tag_prefix` if Lite Slate ever overrides the tag colour (P17 R2-B).
- F26 Session Games table expanded: the scrollbar narrows the game rows but not the header and All games rows, so right-hand columns drift a few px; expansion also hides stack labels (P18 R3-A).
- F27 When reviewing a plan that removes widgets, grep `tests/` for the removed object names; P18 missed a regression in `test_interface_mode.py` (P19 R1-B).
- F28 Full-only localization on the P14 plumbing: Editing, Export, Session, projects, editing tips in `configs/tips/` and a zh-CN README (P14 Q28). Becomes P20.
- F29 Delete-marked review table scrolls horizontally at the minimum width to reach Date and Size / status (P14 R1-C).
- F30 The 52 px start-offset spin box may clip a three-digit value in zh-CN ("999 秒") (P14 R2-A).
- F31 Review Queue Games table drops its game-name labels at the minimum width (P21 R1-A; likely with F26).
- F32 Wrap `mpv_backend.py` "Playback failed (libmpv error {error})" for translation (P21 R1-B). → P31
- F34 The Editing "Review complete — press Shift+Enter again" hint now appears only in the bell; add an inline hint if it gets missed (P23 R1-D).
- F33 Remove three pre-existing unused test imports (`test_ui.py` ×2, `test_interface_mode.py`) (P21 R1-C).
- F24 Sector the inside of Full pages (Editing, Export, Session, Games) into docked panels like Browse (P15 Q1a).
- F35 Give message-keyed notification producers (`scan:<message>`, `error:<message>`) stable keys, or drop non-file dismissal rows not reported for a set period, so `dismissed_problems` stops growing (P28 R1-A).
- F36 Full's minimum window width is about 1189 px (en) and 1127 px (zh_CN): the library reserves its widest page (P27 Q10a), and the content pane has its own minimum. Bring it toward 1000 px, for example by letting the library filter row wrap or shrink (P31 R1-C). → P32
- F37 Update `specs/ui-layout-guide.md` for the Editing "—" count, the tip line moving above the chips at narrow widths, and Lite libraries without a Projects filter (P31 R1-C). → P32
- F38 Localize the Games Fields "Input prefix" header and help text (P31 R1-C). → P32
- F39 Localize the Games Fields Type selector labels `enum` and `freeform` for display, keeping the stored values (P32 R1-A). → P33
- F40 Full tour: 6 spotlight steps (Review Queue, Start review, command bar and chips, Keep/Discard with Shift+Enter, Export projects, Games fields) on the P34 engine, shown the first time Full opens when `tour_full_seen` is unset, plus a Full "Guided tour" Settings entry (P34 Q2, Q6). → P35
- F41 The installer folder check creates the chosen folder on Next; canceling afterwards leaves it empty (P37 R1-C). Fixed in P37 (b3e3d96).
- F42 Add a DFDesign `standards/patterns.md` row "Start menu shortcut with AppUserModelID from Python (no PowerShell)": dfsorter `src/dfsorter/start_menu.py` (P37 R1-D). Done in DFDesign v1.24.4.
- F43 Translate the folder-card "No detected games" text for zh-CN (P38 R1-A).
- F44 Align source badges across the welcome card's folder rows (P38 R1-B).
