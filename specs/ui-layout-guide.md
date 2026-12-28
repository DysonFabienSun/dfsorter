# DFSorter UI Layout Guide

## 1. Purpose and authority

Stable reference for adding or reviewing UI features. Covers layout, typography, colors, component appearance and visual interaction states across every page, menu and application-owned dialog. Native file pickers retain operating-system styling.

This guide owns reusable visual rules. [Main specification](dfsorter-specs-clean.md) owns feature behavior, shortcuts, data semantics and page-specific requirements. Read both before UI work. Explicit page-specific constraints are exceptions, not defaults for new pages. Resolve conflicts explicitly; do not silently redesign approved layouts.

Browse and Editing are reference compositions. Inspect current implementations and equivalent controls before changes; incidental local styling is not permission to duplicate it. [Shared theme](../src/dfsorter/theme.py) owns implementation tokens, fonts, palette and QSS; [shared widgets](../src/dfsorter/widgets.py) own icons, clip cards and rating presentation. Reuse these primitives. Changes to approved values require coordinated guide/theme updates.

Use restrained, slightly cool desktop styling in both light and dark modes: dense,
low-saturation surfaces, subtle borders, quiet sidebars, strong alignment and a large video
area. Both modes use the same docked panel hierarchy. Use gradients where specified for panel
shadows, playback overlays and scrolling. Avoid oversized controls, pill buttons, neon styling,
large rounded cards, pervasive shadows and unnecessary panel borders. The
result should resemble a polished productivity/media tool, not a consumer streaming app or
web dashboard.

Keep implementation history, screenshots and verification results outside this guide. Record completed work and user acceptance separately in [feature tracking](../docs/features.md). [First graphical touchup](legacy/first-graphical-touchup.md) is archival motivation only, never implementation authority.

## 2. Visual foundations

### Semantic color model

Components request semantic roles and must not branch on the active color mode. Theme
resolution maps those roles to the selected Light or Dark palette. Reusable code must not
embed palette hex values or introduce page-specific aliases for an existing semantic role.
Small component-specific roles are allowed when a general role would obscure meaning.

Canonical roles use dotted names in documentation. Python identifiers may use an equivalent
unambiguous form such as `surface_canvas`; do not maintain a second legacy vocabulary.

#### Light palette

| Role | Value | Intended use |
| --- | --- | --- |
| `surface.ground` | `#DCE1E6` | Window ground, gutters, splitter, navigation and caption |
| `surface.canvas` | `#DCE1E6` | Window canvas and video letterbox |
| `surface.workspace` | `#FFFFFF` | Neutral base for ordinary widgets |
| `surface.sidebar` | `#FFFFFF` | Library panel |
| `surface.panel` | `#FFFFFF` | Docked panel bodies and dialogs |
| `surface.panelHeader` | `#F3F5F7` | Reserved structural fill for themed containers |
| `surface.raised` | `#F8F9FA` | Folder cards, chips and header action hover |
| `surface.subtle` | `#FFFFFF` | Neutral button fill and secondary groups |
| `surface.prominentNeutral` | `#FFFFFF` | Brighter neutral fill for the leading Capture folders action |
| `surface.control` | `#F6F8FA` | Sunken inputs |
| `component.libraryToolbar` | `#FFFFFF` | Library filter and search toolbar |
| `component.librarySearch` | `#F6F8FA` | Library search input |
| `surface.hover` | `#EDF1F3` | Ordinary hover state |
| `surface.pressed` | `#E4E9ED` | Pressed and neutral checked state |
| `surface.video` | `#000000` | Video surface only |
| `text.primary` | `#1F252B` | Primary content and control labels |
| `text.secondary` | `#4F5B66` | Supporting information |
| `text.muted` | `#65717C` | Tertiary hints and metadata |
| `text.disabled` | `#A3ABB3` | Disabled content |
| `text.inverse` | `#FFFFFF` | Text on a strong accent fill |
| `border.default` | `#C8D1D9` | Input and emphasized control boundaries |
| `border.subtle` | `#DEE5EA` | Separators and quiet button boundaries |
| `border.strong` | `#AEB8C1` | Emphasized neutral boundaries |
| `border.panel` | `#C3CCD5` | Toolbar dividers and card and chip outlines |
| `panel.edge` | `#101820` at 9% | 1 px docked panel outline |
| `panel.highlightOpacity` | 0 | No inner highlight |
| `panel.drop` / `panel.dropExtent` | `#101820` at 7% / 2 px | Panel shadow, strongest at its inner edge |
| `work.surface` | `#F8F6FF` | Flat working-area fill |
| `work.track` | `#EBE9F7` | Working-area verdict track |
| `work.active` | `#DCD8F0` | Checked Unsorted segment |
| `button.edgeLight` | `#C8D1D9` | Top edge of neutral buttons |
| `button.edgeDark` | `#AEB8C1` | Bottom edge of neutral buttons |
| `accent.default` | `#087F8C` | Primary action, active indicator and meaningful emphasis |
| `accent.hover` | `#066E79` | Hover on strong accent controls |
| `accent.pressed` | `#055E68` | Pressed strong accent controls |
| `accent.soft` | `#E2F2F4` | Quiet accent surface |
| `accent.softHover` | `#D4EAED` | Hover on a soft accent surface |
| `accent.selection` | `#C9E9ED` | Selected items and text selection |
| `focus` | `#087F8C` | Keyboard focus ring |
| `status.success` | `#247A4B` | Keep and success foreground |
| `status.successSoft` | `#E6F4EC` | Keep and success surface |
| `status.warning` | `#9A6700` | Missing suggestions and unavailable sources |
| `status.warningSoft` | `#FFF4D6` | Warning surface |
| `status.danger` | `#C83C43` | Discard, destructive action and blocking error |
| `status.dangerHover` | `#AD3037` | Destructive hover |
| `status.dangerSoft` | `#FBEAEC` | Destructive surface |
| `status.info` | `#316DCA` | Informational state |
| `rating.filled` | `#A66A00` | Filled rating star |
| `rating.hover` | `#C17C00` | Rating hover preview |
| `rating.empty` | `#7C8791` | Empty star for a populated rating |
| `rating.label.1–5` | `#A83245` → `#1F7044` | Bold list rating scale from low to high |
| `component.commandValid` | `#EAF2FB` | Valid command draft |
| `component.timelineTrack` | `#C7E0E3` | Pale teal timeline remainder |
| `component.timelineProgress` | `#087F8C` | Elapsed timeline section |
| `component.volumeTrack` | `#D5E7E9` | Quiet teal volume remainder |
| `component.volumeProgress` | `#3D929B` | Current volume level |
| `component.clipScrollbarTrack` | `#FFFFFF` | Left-pane clip-list scrollbar track |
| `component.clipScrollbarThumb` | `#CDD5DC` | Left-pane clip-list scrollbar thumb |
| `component.clipScrollbarThumbHover` | `#AEB8C1` | Hovered clip-list scrollbar thumb |
| `component.scrollbar` | `#CDD5DC` | Neutral scrollbar thumb |
| `component.scrollbarHover` | `#AEB8C1` | Hovered neutral scrollbar thumb |
| `component.tooltip` | `#252B33` | Tooltip surface |

#### Dark palette

| Role | Value | Intended use |
| --- | --- | --- |
| `surface.ground` | `#0E131A` | Window ground, gutters, splitter, navigation and caption |
| `surface.canvas` | `#0E131A` | Window canvas and video letterbox |
| `surface.workspace` | `#131A21` | Neutral base for ordinary widgets |
| `surface.sidebar` | `#131A21` | Library panel |
| `surface.panel` | `#131A21` | Docked panel bodies and dialogs |
| `surface.panelHeader` | `#172029` | Reserved structural fill for themed containers |
| `surface.raised` | `#1A232D` | Folder cards, chips and header action hover |
| `surface.subtle` | `#1A232D` | Neutral button fill and secondary groups |
| `surface.prominentNeutral` | `#2A3744` | Brighter neutral fill for the leading Capture folders action |
| `surface.control` | `#0E1318` | Sunken inputs |
| `component.libraryToolbar` | `#131A21` | Library filter and search toolbar |
| `component.librarySearch` | `#0E1318` | Library search input |
| `surface.hover` | `#222D39` | Ordinary hover state |
| `surface.pressed` | `#283542` | Pressed and neutral checked state |
| `surface.video` | `#000000` | Video surface only |
| `text.primary` | `#DCE5ED` | Primary content and control labels |
| `text.secondary` | `#A1B1C0` | Supporting information |
| `text.muted` | `#A1B1C0` | Tertiary hints and metadata |
| `caption.text` | `#C5D1DC` | Native caption text in Dark |
| `text.disabled` | `#626C76` | Disabled content |
| `text.inverse` | `#111317` | Text on a strong accent fill |
| `border.default` | `#33414E` | Control boundaries |
| `border.subtle` | `#1C252E` | Separators and quiet card boundaries |
| `border.strong` | `#43525F` | Emphasized neutral boundaries |
| `border.panel` | `#27323D` | Toolbar dividers and card and chip outlines |
| `panel.edge` | `#FFFFFF` at 6.5% | 1 px docked panel outline |
| `panel.highlightOpacity` | 4.5% | White 1 px inner top highlight |
| `panel.drop` / `panel.dropExtent` | `#000000` at 35% / 8 px | Panel shadow, strongest at its inner edge |
| `work.surface` | `#1D1B28` | Working-area base |
| `work.track` | `#161520` | Working-area verdict track |
| `work.active` | `#2E2C3B` | Checked Unsorted segment |
| `button.edgeLight` | `#43525F` | Top edge of neutral buttons |
| `button.edgeDark` | `#27323D` | Bottom edge of neutral buttons |
| `accent.default` | `#43B6C3` | Primary action, active indicator and meaningful emphasis |
| `accent.hover` | `#58C2CD` | Hover on strong accent controls |
| `accent.pressed` | `#32A4B1` | Pressed strong accent controls |
| `accent.soft` | `#173D43` | Quiet accent surface |
| `accent.softHover` | `#1B4850` | Hover on a soft accent surface |
| `accent.selection` | `#1C343E` | Selected items and text selection |
| `focus` | `#4CC1CE` | Keyboard focus ring |
| `status.success` | `#62C98D` | Keep and success foreground |
| `status.successSoft` | `#1C3A2A` | Keep and success surface |
| `status.warning` | `#D9A441` | Missing suggestions and unavailable sources |
| `status.warningSoft` | `#3A2D16` | Warning surface |
| `status.danger` | `#EF6A70` | Discard, destructive action and blocking error |
| `status.dangerHover` | `#FF8086` | Destructive hover |
| `status.dangerSoft` | `#48252A` | Destructive surface |
| `status.info` | `#6AA9E9` | Informational state |
| `rating.filled` | `#E8C45A` | Filled rating star |
| `rating.hover` | `#F0D16F` | Rating hover preview |
| `rating.empty` | `#69717D` | Empty star for a populated rating |
| `rating.label.1–5` | `#FFA0A8` → `#79D7A0` | Bold list rating scale from low to high |
| `component.commandValid` | `#172B40` | Valid command draft |
| `component.timelineTrack` | `#23434A` | Dark teal timeline remainder |
| `component.timelineProgress` | `#43B6C3` | Elapsed timeline section |
| `component.volumeTrack` | `#29434A` | Quiet teal volume remainder |
| `component.volumeProgress` | `#3698A3` | Current volume level |
| `component.clipScrollbarTrack` | `#131A21` | Left-pane clip-list scrollbar track |
| `component.clipScrollbarThumb` | `#43525F` | Left-pane clip-list scrollbar thumb |
| `component.clipScrollbarThumbHover` | `#5A6B7B` | Hovered clip-list scrollbar thumb |
| `component.scrollbar` | `#43525F` | Neutral scrollbar thumb |
| `component.scrollbarHover` | `#5A6B7B` | Hovered neutral scrollbar thumb |
| `component.tooltip` | `#0E1318` | Tooltip surface |

Both palettes additionally derive pending-rating values from their adjacent semantic roles.
Populated tags use the rating/gold family, not the main
accent. Working-title metadata uses `text.secondary`; it must not have a theme-specific hard-
coded color.

Teal means primary interaction, focus, selection, playhead or I/O markers.
It is not the default hover color for ordinary controls. Green means Keep or success; red
means Discard, destructive operations or blocking errors. Warning amber means suggested
missing metadata or unavailable sources. Gold rating tokens are reserved for stars and tags.
Clip-list rating labels use their dedicated five-step scale. Pending triage uses muted gray.
Always retain text or shape cues in addition to color.

#### Ranked game palette

Rank games by catalog clip count, with alphabetical ties. Share the seven ranked colors across
folder cards, Review Queue, library tags and working-title game codes. Unranked games use the
neutral treatment appropriate to each component.

| Rank | Light | Dark |
| --- | --- | --- |
| 1 | `#C2457F` | `#E37BA8` |
| 2 | `#B87814` | `#E2A64E` |
| 3 | `#3565C4` | `#5E8FE8` |
| 4 | `#6E8A1F` | `#A9C35B` |
| 5 | `#B05E2B` | `#D58C5C` |
| 6 | `#8C7650` | `#C7B08A` |
| 7 | `#6F55C9` | `#9C82E6` |

#### Full and Lite appearance

Full and Lite share a slate library and a violet working area in Dark and when System resolves to Dark. Lite uses filled controls (`#1E2832`), an inset search field (`#10161C`), its own hover and pressed values, quieter control borders and a soft primary fill. Scrollbars are neutral and recorder markers use secondary text in both themes. See §3 for navigation.

### Theme selection and switching

Settings contains an **Appearance** tab with **Theme: System / Light / Dark**. Light is the
default when no preference exists. The selection is saved in `data/settings.yaml` and applies
immediately to all application-owned windows, menus, dialogs, custom-painted controls, rich
text and icons.

General's Share group uses an **Output quality:** label and ordinary noneditable select box in the same horizontal label/buddy/control/stretch arrangement as Appearance's Theme row. Reuse its typography, padding, popup, focus and hover behavior without custom delegates, fixed selector widths or local stylesheets. Keep a wrapped shared-secondary description beneath the row and use the existing group spacing.

The **Video** tab uses one **HDR video** preference group with **HDR input range:** (Automatic / File metadata / Limited / Full) and **HDR-to-SDR mapping:** (BT.2390 / Legacy — Hable). Below the selectors, show a default-on **NVIDIA HDR override** checkbox followed by the shared gray (`text_secondary`) circle-help control with an 8 px gap and expanding space to the right. Hover displays the explanation; clicking opens the same explanation. Keep this control available for explicit range selections while explaining that it applies only to Automatic. Align both label/buddy/control rows in shared columns and leave expanding space to the right. Reuse the existing noneditable selector typography and all interaction states. A wrapped secondary explanation states application-wide HDR scope, Automatic filename correction, explicit range choices, native HDR preservation and explicit failure without Legacy substitution. Share surfaces show the effective HDR mapping and input range in compact wrapped secondary text; omit it for SDR clips. Failed HDR thumbnails keep the normal empty placeholder and explain the error in their existing tooltip.

General's Updates group follows the same arrangement for **Download source:**, with a noneditable dropdown and a wrapped shared-secondary explanation beneath it. Update download and local ZIP verification dialogs use the shared progress bar styling, with phase, percentage and decimal MB in the label; unknown-size downloads retain the shared indeterminate bar.

General playback settings use the existing grouped controls. Indent **Use separate start positions for Browse, Editing, and Export** 12 px beneath the unified start-position row, with a compact 4 px vertical gap. Separate start positions show an
outlined group with aligned Browse, Editing and Export enable and seconds controls; the unified
enable and seconds controls are hidden while that group is shown.

Place the **Interface** label and Full / Lite dropdown in one row above the playback group in General. Use the same form typography, alignment and dropdown styling as the Theme row.

Use 8 px between controls within Settings groups and 12 px between groups. The playback seconds
fields are 52 px wide, with compact arrows, and fit the full `999 s` value. Use a compact
spin-box height with a 1 px top and 3 px bottom margin so each complete frame sits slightly
above its checkbox text. Shift the value text 1 px upward within the frame for even vertical
padding. Keep this styling consistent in unified and separate Browse, Editing and Export rows.

Manage unavailable clips uses a scrollable dialog with one two-line group per immediate original parent folder. Keep the full path visible or wrapped with its full value in a tooltip; align Do nothing, Delete…, and Reassociate… on that path row. Use muted secondary text for the composition, date and cached-size row. Avoid selection-only actions and per-clip checkboxes; each group action names its scope and destructive confirmation exposes affected full paths.

System resolves through Qt's operating-system color-scheme API and updates while DFSorter is
running when the system scheme changes. DFSorter still uses the palettes above; System does
not delegate its component design to the platform. A sun/moon icon button appears beside
Settings in the top-right toolbar. Its tooltip names the action, for example
`Switch to dark mode`. It toggles explicit Light/Dark. From System it selects the explicit
mode opposite the currently resolved appearance.

Theme changes must invalidate theme-dependent icon/pixmap caches and repaint custom delegates
and widgets. Components must never retain colors captured from the previous mode.

### Typography, spacing and dimensions

Use Segoe UI on Windows, then installed Inter, Arial and Qt's sans-serif fallback. For Chinese glyphs, prefer installed Microsoft YaHei UI; prefer Microsoft JhengHei UI first on Traditional Chinese Windows locales. Bundle Geist and its redistribution license for docked panel headings. Register the bundled family through Qt and use the UI semibold face if it is unavailable, with the existing CJK fallback in either case. All dimensions below are logical pixels and scale with Qt's display scaling.

| Tokens | Values |
| --- | --- |
| Font sizes xs / sm / md / base / card title / lg / xl / xxl | 11 / 12 / 13 / 14 / 14 / 16 / 20 / 26 |
| Panel heading / header summary / pane heading font sizes | 14 / 12 / 16 |
| Weights regular / medium / semibold / bold | 400 / 500 / 600 / 700 |
| Spacing 1–6 | 4 / 8 / 12 / 16 / 24 / 32 |
| Radius none / structural / sm / md / lg | 0 / 2 / 3 / 5 / 7 |
| Control radius | 4 |
| Control compact / normal / large | 24 / 32 / 36 |
| Toolbar / navigation / panel strip / strip action height | 28 / 34 / 26 / 22 |
| Icons xs / sm / md / lg / xl | 12 / 14 / 16 / 20 / 24 |

Ordinary controls and menus use 13 px regular. Secondary and card metadata use 12 px. Editing working titles use 13 px regular metadata in `text.secondary`, 13 px game codes in the shared ranked color at weight 600 (muted regular outside the top seven) and regular separators in `text.muted`, and 16 px bold mainline in `text.primary`. Separate metadata and mainline with ` | ` only when both are present. Retain wrapping. When no populated field contributes to the configured title display order, show the original filename followed by a smaller, secondary-colored “— Working title not set” hint. Home, Review Queue and Games use the docked strip as the page heading. Compact pane headings use 16 px semibold primary text. Where icons accompany headings, align the painted text and icon centers. The integrated Review queue header shows the numeric review position as secondary text beside its title, and keeps its right action near the pane edge. Avoid excessive bold text and bordered metadata boxes. Format multi-value metadata as readable comma-separated text, never Python list syntax.

Use 12 px panel padding, 4–8 px gaps within groups, 12–16 px between groups, and 24 px between large sections. Prefer 32 px ordinary actions, 36 px prominent commit actions, and 28 px icon toolbar controls. Full button/input radius is 4 px; structural panels and grouped containers use at most 2 px. Avoid simultaneously visible nested rounded container contours within 16 logical pixels: remove redundant framing or square the inner container. This rule excludes ordinary controls, menus, tooltips and transient row highlights. Font metrics take precedence over dimensions where necessary to avoid clipping. Empty space may remain when a screen has little content; deliberate alignment and constrained group widths should keep content from appearing stranded.

Combo boxes use a shared list-style popup. Show every item when the list fits within the combo's visible-item limit, with no scroll arrows or clipped rows; longer lists scroll only after that limit. Give popup entries 4 px vertical and 8 px horizontal padding, including the game fields Type choices. Type choices show localized labels and store `enum` and `freeform` in YAML. Keep the closed combo at its ordinary compact control height. Use shared styling and Qt's item-based popup sizing for all combo boxes rather than fixing individual popup heights.

Indent subordinate checkboxes by 12 logical pixels relative to the parent control or row.

Checkbox label areas remain transparent so their text sits on the actual parent surface in every theme and container, including subtle and outlined groups. The indicator itself retains a visible square border when unchecked and a filled, marked square when checked. Keep the focus state without painting a separate background behind the label. Check new checkbox controls on their intended parent surface in both themes.
Keyboard focus on checkboxes strengthens the indicator border with `focus`; it never draws a rectangle around the label text. Selector popups retain the shared cyan row highlight and keyboard navigation without a native gray focus rectangle wrapped around the item text.

Informational tips in dialogs use a quiet `accent.soft` surface with a 2 px `accent.default` left edge, a 16 px Lucide info icon in `accent.default`, and wrapping ordinary body text. Keep the icon and text in one horizontal row with layout-managed padding; do not use a warning color for optional guidance. In the capture-folder preview, show this tip only when the selected folder name resolves to a known game. Its message suggests selecting the parent recordings folder to include sibling game folders, while allowing the selected game folder to be added as-is. Verify the tip in Light and Dark modes and with long paths or translated text.
Editing freeform registration offers use the existing command feedback font size
and muted color, with bold offer text and an underlined value. Confirmation keeps
the same hint styling, with an underlined value and regular surrounding text. Neither
state adds an icon, background or border. Separate feedback actions with ` · `.
YAML-backed game rows show the run's Editing registration count as `(+1 named value)` or
`(+N named values)` in `accent.default` cyan, on the same secondary metadata line
after YAML size. Use the shared secondary metadata font and preserve row alignment
and selection/hover states; elide long summaries and retain a complete tooltip.

### Add / Manage capture folder dialog

Use 16 px outer padding and a 550 px minimum width. Anchor the content to the top. Keep the
dialog height driven by its contents rather than a fixed target. Put the Folder label, a compact
noneditable path field, and Edit folder… on one row. The path field expands between the label and
button and uses a 16 px folder icon, a subtle surface, and a border. Middle-elide long paths so
the drive and final folder name remain visible; show the complete path in a tooltip and offer a
Copy full path context action. A completed folder selection restarts inspection and preview,
including when the same path is chosen. Canceling the picker leaves the preview open.

After a 12 px gap, show the emphasized video total with a 16 px video icon, then the game
counts with **No game** last when present. Use aligned secondary labels and right-aligned
semibold values, with subtle row separators. Rows and their containing area share the dialog surface;
avoid bordered result cards and contrasting row backgrounds. Show at most six game/count rows
before the results area scrolls. Allow it to grow when the dialog grows. Show the short, muted
automatic detection explanation and any inspection warnings beneath the counts.

Below the path row and above results, show Game assignment with Detect from folder names,
Assign one game, and Leave unclassified. Default to detection. Only Assign one game shows a
game selector, initially Select a game…. Disable Add until a registered game is selected.
Keep the assignment group available for empty or fully classified folders. Explain the recursive,
persistent scope and preservation of existing assigned games in muted text; keep Games…
guidance nearby. Report the count of conflicting folder detections when assigning one game.
In a recorder folder dialog, show the disabled Detect from folder names selector with a muted explanation.

For a manual folder in automatic mode, place the mapping table 12 px below the results
and their notes. Align **Game folder**, **Clips**, and **Game** in shared columns. Show
the relative path, a right-aligned semibold clip count, and a game selector in each row.
Use the root folder's name with a muted “(this folder)” beneath it for the root row.
List **Detected: &lt;game&gt;** or **Detected: no game**, then a separator, existing games in
alphabetical order, **New game…**, and **No game**. Mark pending games with “(new)”.
Open **New game…** in a compact modal with Name and Code inputs, inline validation,
and right-aligned Cancel and primary Create actions.
In Lite with driver profiles available, place the search field and scrolling profile list above
the read-only Name and editable Code fields. Keep the same action placement and validation.

Reuse this dialog for **Manage capture folder**, replacing Edit folder… with **Relink folder…**
and Add folder with **Save**. Show current scanning status in secondary text beneath the
path and label the composition **Catalog**. Update the composition live as mapping choices
change. For a positive reassignment count, put the muted, right-aligned “n clips will change
game.” line immediately left of **Save**. Keep **Remove folder…** at the left of the footer in
the shared danger style, separated by a stretch from right-aligned Save / Cancel. Display
unavailable saved games with the configuration-unavailable suffix. See [§11.2 of the main
specification](dfsorter-specs-clean.md#112-capture-folder-ui) for assignment, saving, and relinking behavior.

Show the existing parent-folder tip only in automatic mode when the selected folder name resolves to a known game.
Its message should suggest using Edit folder… to select the parent recordings folder while
allowing the current folder to be added as-is. Use the shared quiet informational-tip styling.
Keep 4–8 px within groups and 12–16 px between groups. The footer has a subtle top divider,
12 px top padding, and right-aligned Add folder and Cancel actions with an 8 px gap. Keep the
footer visible when content needs to scroll on a small screen. Avoid shadows, gradients,
unnecessary framed blocks, and fixed heights that clip text.

For other compact read-only result forms, align the first data label with its section heading.
Use two columns: left-aligned secondary labels and right-aligned semibold values. Keep each
label/value pair in one row, with a subtle divider beneath each row. Place the rows on their
containing surface; do not offset a separate row background from the heading or leave the data
as one prose label.

### Surface and border hierarchy

Show `surface.ground` around the workspace and between panels. Neutral panel bodies use
`surface.panel`. Docked panels use the palette's 1 px translucent edge and 2 px corners.
Dark adds the 1 px inner top highlight. Use `surface.control` for sunken inputs and
`surface.subtle` with lighter top and darker bottom edges for raised neutral buttons.
Reserve interior borders for meaningful groups, dividers and control states.

Use integrated, transparent docked panel headings in both interface modes and themes.
Headings use 14 px Geist semibold in title case and a muted 16 px icon. Use a 36 px header
height, 15 px inset and 8 px icon gap. Summaries use 12 px regular `text.muted`; actions use
22 px ghost buttons. Preserve the Share bar's 44 px row, with the same heading typography
and icon alignment. Use these icons by panel.

| Panel | Icon |
| --- | --- |
| Library | `library` |
| Capture folders | `folders` |
| Review Queue and Editing's queue header | `list-todo` |
| Editing | `pencil` |
| Export | `package` |
| Games page and sidebar headings | `gamepad-2` |
| Lite Game identity | `id-card` |
| Preview | `monitor-play` |
| Clip | `film` |
| Share | `share-2` |

The panel containing keyboard focus has 12 px by 2 px `accent.default` corner ticks at the
top left and bottom right. Focus outside the panels leaves all corners quiet. Keep the ticks
within the panel frame. Paint the theme's soft panel shadow on the workspace ground.
Keep native video free of ancestor graphics effects. Hide workspace gutters, strips,
panel borders, ticks and shadows in Browse fullscreen. Menus, popovers, transient overlays
and modal dialogs may use shadows when Qt renders them consistently. Avoid decorative
animation. Ordinary hover or selection transitions must remain short and preserve immediate
input, theme switching and navigation.


### Working area

The right column uses `work.surface` on every page, including the Browse Preview, Clip and
Lite Share frames. Light uses flat lavender `#F8F6FF`. In both interfaces, Dark Home,
Review Queue and Games use flat violet `#1D1B28` wherever those pages are available. Dark
Browse, Editing and Export use one opaque glass field aligned to the working column. Each
frame draws its portion of the field and paints its panel edge over it. The gutters and
library keep their own surfaces. The video and letterbox stay opaque.

Tint the current theme's `work.surface` violet using the displayed clip's thumbnail. Cache
the two gradient colors once per source and keep up to four rendered field sizes across page switches.
Flat pages retain the cache without processing their selection. With no clip or thumbnail,
fill with flat `work.surface`.

1. Center-crop the thumbnail to the reference working column's aspect ratio and scale it
   smoothly to 32 × 36 px. For each pixel, compute HSL chroma as
   `saturation × (1 − |2 × lightness − 1|)`.
2. Compute the chroma-weighted circular mean hue and divide total chroma by the full
   pixel count. Build a chroma-weighted histogram with twelve 30° hue bins, taking bins
   in descending weight. Skip bins below 15% of the strongest bin's weight
   (`work_glass_palette_min_share`) or within 50° of a selected bin's hue
   (`work_glass_palette_separation`). A bin's hue is its chroma-weighted circular mean.
   Average the brightest and darkest thirds of the pixel lightnesses separately.
3. Tint the main color with the overall hue and mean chroma, using the bright average.
   Tint the second color with the second selected bin's hue, using the dark average.
   Weight that bin's mean chroma by `min(1, 4 × its share of all seed pixels)`,
   with a floor of half the overall mean chroma. If there is no second bin, use the
   overall hue and 40% of the overall mean chroma.
4. For either tint, the weight is `min(1, chroma / 0.12)` (`work_glass_full_chroma`).
   Take the shortest signed hue distance from the base to the tint hue in (−180°, 180°].
   Clamp it to ±45° (`work_glass_hue_cap`), multiply by the weight and add it to
   the base hue. The presence of this token enables the Dark glass. Add
   `0.16 × weight` to the base saturation (`work_glass_saturation_gain`) and cap it at 1.
   Add `0.12 × (bright or dark average − 0.3)` to the base lightness
   (`work_glass_lightness_gain` and `work_glass_lightness_pivot`) and clamp to
   [0.10, 0.19] (`work_glass_lightness_min` and `work_glass_lightness_max`). If the
   tints differ by less than 0.04 in lightness (`work_glass_tone_spread`), raise the
   main color by 0.025 and lower the second by 0.02 within those bounds.
5. Draw a linear gradient from the main color at top left to the second at bottom
   right. Overlay a white streak from (0.2w, 0) to (0.75w, 0.55h), with alpha zero
   at stops 0, 0.38, 0.62 and 1 and alpha 13/255 at 0.5
   (`work_glass_streak_alpha`). Fade a 3 px white top edge from alpha 20/255 to
   zero (`work_glass_edge_alpha`), then tile fixed-seed 128 × 128 grayscale grain in
   Overlay mode at 3.5% (`work_glass_grain`). Rendered test samples, including the
   top edge, must meet WCAG contrast of 7:1 for primary text and 4.5:1 for secondary text.

Clip-loading covers, including the Editing command cover, paint the aligned glass slice or
the flat working-area color. Page-transition covers use the outgoing page grab when available.

Use the following component roles within the working area. Generate scoped rules from the
shared stylesheet, keeping the original control states and cascade. Custom painters use
the same role substitutions. Top-level menus, combo popups and tooltips use the slate palette.

| Working-area token | Replaces | Dark | Light |
|---|---|---|---|
| `work.raised` | `surface.raised`, `surface.subtle` | White at 4% | `#FFFFFF` |
| `work.hover` | `surface.hover` | White at 7% | `#4C3C8C` at 6% |
| `work.pressed` | `surface.pressed` | White at 11% | `#4C3C8C` at 10% |
| `work.prominent` | `surface.prominentNeutral` | White at 10% | `#FFFFFF` |
| `work.control` | `surface.control` | Black at 22% in Full, white at 7% in Lite | `#FFFFFF` |
| `work.border` | `border.default` | White at 10% | `#4C3C8C` at 18% |
| `work.borderSubtle` | `border.subtle`, `border.panel` in custom painters | White at 6% | `#4C3C8C` at 10% |
| `work.borderStrong` | `border.strong` | White at 18% | `#4C3C8C` at 30% |
| `work.volumeTrack` | Volume slider remainder | White at 14% | `#4C3C8C` at 18% |
| `work.volumeFill` | Volume slider level | `text.secondary` at 70% | `text.secondary` at 70% |
| `work.edgeLight` | `button.edgeLight` | White at 14% | `#4C3C8C` at 18% |
| `work.edgeDark` | `button.edgeDark` | Black at 30% | `#4C3C8C` at 26% |

The working-area library search and Lite verdict track use `work.track`. The working-area volume slider uses `work.volumeTrack` for the remainder, `work.volumeFill` for the level, and the same handle colors as the player icons: `text.secondary` at rest and `text.primary` on hover. Checked Unsorted
uses `work.active`. Primary actions, semantic fills, selection, focus, rating and game
colors, and the timeline retain their shared roles.

### Controls and visual states


- Neutral buttons use `surface.subtle`, neutral hover and pressed colors, a `border.subtle` boundary with `button.edgeLight` at the top and `button.edgeDark` at the bottom, and 9 px horizontal padding. Use even 5 px vertical padding for Browse Clip actions so Share aligns with the codec text. Elsewhere use 3 px top and 5 px bottom padding (the same shift on status counters and compact disclosures) so Segoe UI and Microsoft YaHei labels sit optically centered, including at 150% display scaling. Primary buttons use a filled `accent.default` surface with `text.inverse` for the singular commit action in a local context. Secondary actions remain neutral. Ghost/icon toolbar buttons have no visible border at rest. Destructive buttons use danger text with a danger-soft surface. Reserve strong red fill for confirmation-level emphasis. Disabled controls retain the subtle neutral fill, subtle border and disabled text/icon colors. Avoid fading whole widgets into illegibility.
- Navigation sits at the top of the application on a continuous `surface.ground` strip, with compact rectangular text-only tabs and no menu bar, outer top gap or bottom border. The workspace begins below it with a 6 px gutter. Labels are 14 px medium, with semibold active labels. Inactive tabs use secondary text, transparent backgrounds and a neutral hover surface. The active tab uses primary text and a straight 2 px `accent.default` bottom indicator. An extremely subtle active surface is permitted. Keep side borders quiet and accent on the indicator. Theme and Settings remain right-aligned utilities.
- On Windows versions that support caption coloring, the native caption and border use `surface.ground` and the title uses `text.primary`. Apply these colors when the window appears and after theme changes. Keep the system caption and controls on every platform.
- Inputs use `surface.control`, a `border.default` boundary, primary text, muted placeholders, a quiet neutral hover and an unmistakable focus treatment. Use a 2 px focus ring where QSS and geometry permit without layout movement; otherwise use an equivalently clear inset/outline treatment. The command bar uses the same idle styling and `component.commandValid` when valid. No neon glow or native dotted focus rectangles. **All text boxes on every page and in every application-owned dialog must release keyboard focus when clicking outside the box**, including labels, blank surfaces and controls that do not accept focus. This includes Browse custom title/output folder fields, command/search fields, multiline editors, inline table editors, editable combo boxes and spin-box text inputs. Retain entered text and existing save/validation behavior; the clicked control still performs its normal action. Clicking inside the field or its own child controls retains normal editing; popup menus keep their own focus. Restore applicable page shortcuts once text input loses focus. Focus behavior follows main specs §13.2.
- Optional ghost-expanded command aliases use the input's primary text color for matched typed letters and `text.muted` for decorative letters in both themes. Preserve the command bar's existing input, selection, focus, and validation styling.
- Triage controls are neutral unless active: Keep uses success-muted/success; Discard uses danger-muted/danger; Pending uses pressed-surface/strong-border/secondary-text.
- Project management uses the Export selector and More menu (Rename and Delete), with New project… as the final action in the selector. Editing uses compact current-clip membership and review controls. Keep destructive actions in the management menu; project deletion behavior follows main specs §14. Every icon action has a tooltip and accessible name.
- Use vendored Lucide SVGs: 16 px utility icons, 20 px transport icons. Default/hover/active/disabled icons use secondary/primary/accent/disabled text tokens. Render Lucide icons at three times each target device-pixel resolution and smoothly downsample to their specified display size by default, including at high DPI; keep device-pixel-ratio handling in the shared `icon()` helper and follow [Small icon rendering](#small-icon-rendering) for final bitmap selection and placement. Tooltips include actual shortcuts when applicable.
- Rating uses 18 px SVG stars with 4 px spacing, gray unfilled stars for a populated rating, gold filled stars and lighter gold hover preview. Keep small `x` clear action visually adjacent; a valid drafted rating shows static dull-yellow stars and a disabled clock in its place. Keep interaction guidance in the stars' tooltip; rating interactions follow main specs §13.7.
- Metadata-style clip lists show game, an optional bold `R1`–`R5` label, capture-folder name, an optional yellow HDR label and verdict in that order. Rating uses the theme's five-step low-to-high scale; unrated clips omit that segment. Reserve space for HDR before eliding long folder names in the middle. Browse retains capture time and folder on its second line, followed by the same HDR label. The full tooltip includes HDR when present. HDR thumbnails use SDR tone mapping and refreshed cache keys.
- Video is black. Use a **7 px timeline groove** with a larger hit area, pale teal remainder and strong teal elapsed section/playhead. Use focus-cyan saved I/O markers with bold I/O labels and accent range tint at 18% opacity. Pending In and Out have distinct bold labels (·I and ·O). Timeline and volume slider widget backgrounds are transparent so only their grooves, handles and markers are painted. The volume slider uses a 56–100 px widget width, 18 px widget height, 3 px groove and 10 px handle. Use the working-area volume tokens on glass and the shared teal track colors outside the working area. Center the slider optically with the volume icon and time text. Leave 4 px between Mute and the slider, and 16 px between the slider and the time readout. Transport/audio/time controls remain directly below.
- Scrollbars are 8 px, transparent-track, neutral-thumb with lighter hover and no arrow buttons. The workspace splitter uses a 6 px `surface.ground` handle and a 1 px centered hover line.
- Tooltips appear after a 200 ms hover delay throughout the application. They use `component.tooltip`, 12 px text, a default border, theme-appropriate tooltip text, compact 3 px horizontal padding and optical vertical padding of 0 px above / 2 px below, with 4 px corners. Secondary metadata recedes; populated title tag prefixes use the theme's gold/tag role in bold at 1 px below the surrounding title size and remain hidden when empty. Valid commands use `component.commandValid`; incomplete, invalid and briefly saved commands use warning, danger and success bottom borders respectively. Keyboard focus retains its teal outline; other command backgrounds stay neutral. Unset rating uses the existing danger color for star outlines only, with no background highlight.
- In the command checklist, YAML-inferred fields use `◇` in `accent.default` while previewing. Recent command history renders inference provenance after the normal command in the 11 px muted helper style.
- Checklist field tooltips retain the shared tooltip styling. Show long enum value lists in compact columns, with aliases beside their canonical values and enough width to keep each value readable. Italicize alias text only; keep its parentheses upright.

Every applicable interactive component has intentional rest, hover, pressed, focused,
disabled and selected states. Ordinary text targets at least WCAG AA 4.5:1 contrast, and
important focus/control indicators target 3:1 against adjacent colors. These are practical
design checks rather than a claim of formal application-wide WCAG conformance.


## 3. Application shell and side panes

### Navigation and workspace

```text
Home  Browse  Review Queue  ›  Editing  Export  Games   [stretch]   [Full | Lite]   Undo Redo   Notifications Output Jobs Theme Settings
-----------------------------------------------------------------------------------------------------------------
Left pane: shared list and filters | Main content: page/player and information
```

In Full, the static chevron uses muted text and keeps normal tab padding on each side. Review Queue uses the standard selection underline while open. On other pages it has a 2 px gray rail with a quieter teal fill proportional to reviewed clips. Keep and Discard count as reviewed, including when the source is unavailable. During a review, the Review Queue tooltip reads **N of M reviewed**, and Editing shows **N/M** beside its label in small muted text, accented while the tab is active. With no review, the rail has no fill, the chevron, Editing and its **—** count use disabled text colors, and Editing has a **Create a review queue first** tooltip.

Use two resizable columns on every page. There is no right Projects pane or hanging tab. Preserve the library width as navigation changes; recovered space and window growth go to main content. Normal and maximized windows use the same composition. Utilities use shared icon styling, tooltips and accessible names. Follow main specs §9.4 for reset and persistence behavior.

Place the **Full | Lite** switch immediately left of Undo in both modes, with a 4 px leading gap and 12 px before Undo. Make the switch 28 px tall with a single 1 px `border.default` outline, 4 px outer corners, and a 1 px `border.default` divider. Give both segments the same width, sized from the wider semibold label with 12 px horizontal padding and at least 52 px. Fill the full inner height of the outline; only keyboard focus (not a mouse click) shows the focus underline. Display both labels in all caps with 106 % letter spacing; the source strings stay **Full** and **Lite**. Set the selected segment in 13 px semibold `text.primary` on `accent.soft` with square inner corners. Set the other segment in 13 px medium `text.secondary` with a transparent resting fill and `surface.hover` on hover. Use `surface.pressed` while pressed and retain a visible keyboard focus indicator. The disabled switch uses `border.subtle` for the outline and divider, `text.disabled` for both labels, and `surface.subtle` for the selected fill. Center a 6 px `status.warning` dot on the top-right corner of the outline when a restart is pending. Keep the navigation tabs on one row at the minimum window width. See main specs §9.6 for the switch behavior and tooltips.

The library occupies one panel. Home, Review Queue, Editing, Export and Games each use a single
center panel. Browse stacks Preview and Clip panels in the center with a 6 px gutter.
On Home, Browse and Export the library list runs to the panel's bottom border, unless Lite's
delete-marked footer is shown; its bottom fade is the scroll cue. In Chinese, stacked card lines
(title and detail, folder card lines, folder game rows) get 2 px more spacing than in English.
Notifications sits between Redo and Output Jobs in Full and Lite. It uses an icon-only 26 px
navigation button with no menu arrow, 16 px after Redo and 8 px before Output Jobs.
The bell shares the Output Jobs outline and hover and pressed styling.
A filled `status_warning` circle at the bell's top right shows the unseen problem count in 10 px
semibold `text_inverse`. Display `9+` above nine, and hide the badge when the count is zero or
the menu opens. The navigation tooltip and accessible name include the actual count when positive.
The panels end at the 8 px window ground.

The Notifications dropdown shares the Output Jobs width, heading, close control and card styling.
Problems appear first, with a warning dot, a one-line title, a secondary reason with the full text
in a tooltip, and Dismiss. File problems also offer Show in folder. Messages follow with local
`HH:mm` timestamps, newest first, and Clear in the section heading. Empty sections are hidden.
With both sections empty, show **No notifications**.

Output Jobs sits between Notifications and Theme as an icon-only 26 px navigation utility with no menu arrow. Its icon and outline share a vertical center; the icon turns cyan while output jobs are active, and its tooltip gives the outstanding count. Its compact dropdown shows each job's name, phase, progress bar and Cancel, Resume or Dismiss action. Failures use danger text. A successfully submitted Share briefly uses the shared success palette on its initiating control.

Populated Output Jobs uses compact cards with a subtle surface and border. Each card shows Share and the clip's game or Export and the project name, followed by the planned Share filename or the Export clip count in secondary text. Actions align at the top right. A colored status dot, state and percentage precede the current phase and a thin full-width progress bar. An icon button to the right of the phase opens the output folder; completed Share jobs show a distinct file-search icon and select their generated file in Explorer. Project Export jobs show a folder-open icon and open the export folder without selecting a file. Running uses the accent color, completion uses success, failure uses danger, and queued or canceled states use muted gray. Cards stack with a small gap.

The dropdown has a compact heading and a top-right Close icon. An automatic opening for Export submission or resume stays open until dismissed, and starting Export stops any existing auto-close timer. Share-only automatic openings close after four seconds unless the menu receives pointer or keyboard input; manual openings do not start this timer. Successful Share and Export completions mark the navigation icon outline with status.success until the icon is clicked or activated by keyboard. This outline takes precedence over active/attention borders, including hover and pressed states, while preserving existing icon and background colors. Keep the indicator across popup opening/dismissal and subsequent job activity; later successes mark it again. Failed/canceled jobs retain existing attention behavior and do not set this indicator. While the current clip has a queued, running, or canceling Share, its Browse button reads **Share in progress** with a spinning disabled icon, and icon-only Share controls show the same status in their tooltip and accessible name. After a visible Share completes successfully, the Browse button reads **Shared** with a checkmark on the right; Browse fullscreen and Editing icon controls show a green checkmark with a **Shared** tooltip. These controls use the shared success palette and stay disabled until the clip or pane changes.

Full and Lite use muted Slate caption text `#C5D1DC` where supported in Dark. Lite uses the native caption as its only app title. Align tabs with the outer workspace panel edge (10 px) in a 42 px target row. Give the active tab a soft selection fill and align utilities at the right. The first settled layout and explicit reset target a 37% library share of usable splitter width.


Lite controls use soft fills, a subtly inset search field with a search icon, 5 px radii, quiet ghost actions and restrained destructive fills. Distinguish hover, press, keyboard focus, disabled and selected states.

### Left pane

The Library strip shows the count of clips in the current list at the right. Below it, order search and filters, the compact heading/action row when required, the expanding clip list, then the page-specific footer. In Full, Home, Browse and Review Queue place Clips, Games and Projects beneath search, with availability and capture-time sort actions at the right. Review Queue adds Captured after Projects. On each page, keep the filters and trailing actions on one line while all visible controls fit. When they no longer fit, wrap to two lines. Keep Clips and Games on the first line and move Projects, Captured where present, and the trailing icon actions to the second. The search field shrinks with the panel. Use the widest wrapped row across all three pages to set a shared minimum library width. Switching tabs keeps the divider in place, but the clip list may move vertically as the number of filter rows changes. Lite libraries offer Clips and Games filters. Browse uses independent dropdown selections and an independent saved availability preference while retaining the same filter button styling, spacing and states as Home and Review Queue. queue-based Editing uses a Review queue heading with Next pending action. Atomic single-clip Editing replaces that heading with **Single clip**, hides Next pending and the progress footer, and shows exactly one card. Use the shared integrated header inset and icon gap. Align its action to the card edge and footer text to the card title. Library search and filters sit on the panel surface above a 1 px `border.panel` divider. Use the shared 12 px panel inset and an 8 px gap between search and filters. Align their left edges. Metadata clip rows shift their title text right to make room for the standalone verdict dot. The list body retains an 8 px right and 4 px bottom margin. Home, Browse and Review Queue have no top gap between the divider and the clip list. Other clip-list panes retain a 4 px top margin. Keep these offsets local to the library components.

Keep lists tall and keep the command area in the center panel. Hide empty error rows. The Editing header uses the same toolbar surface across the pane width, with equal visible top and left insets for its title. Center the title, numeric position and right icon vertically. Lower the position text optically by about 1 px to align its writing line with the title. Review progress text sits at the bottom left with an 8 px inset. Filters and footer visibility follow page requirements.

When the final-clip pending reminder is active, outline Next pending clip in `status.danger` with a 2 px stroke inset by 1 px, the shared control radius and a smooth three-second opacity pulse from full to 25% and back. Preserve its normal icon, hover, pressed and focus styling. Append ` · N still pending` to the footer, using danger color only for the pending text and retaining the existing secondary font. Stop the animation while the button is hidden; atomic Editing has neither reminder nor footer.

The Games sidebar replaces the Library strip with a Games strip. Put the New game and Reload icon actions at its right edge in Full and keep Reload in Lite. Give the actions accessible labels and tooltips. Place Search games in its own toolbar directly below the strip with the shared 8 px inset and a bottom divider. Leave the bottom of the pane empty. The game list meets the search toolbar and both side edges of the pane. Adjacent row surfaces have no vertical gap. Each row shows the canonical game name in primary text above a muted display code and total configured field count, including reserved fields. Invalid YAML uses its filename and an **Invalid configuration** secondary line. Center the two-line text block vertically with roughly 8 px of space above and below it. Follow the shared library-list treatment for a subtle selected surface spanning the list width, a 3 px cyan left accent flush with the list background's left edge, a quiet hover surface, and keyboard focus. Size rows to contain all painted content without overlap.

Search is the primary filter entry. Filter menu buttons beneath it share height, radius, padding, border treatment and arrow placement. Clips, Games and Projects use persistent checkboxes for multi-selection. Captured uses the same checkmark styling and checks exactly one option. Allow button widths to follow their current labels. Keep the toolbar plane flat without an enclosing rounded card. Search keeps
rounded input styling with a quiet resting border, stronger hover border and accent focus ring.

### Clip cards



Use one shared delegate in all left-pane library, Review Queue and Export views. Home, Review Queue and Editing clip rows have a 53 px body; Export uses that same base with one additional secondary-text line for membership and blocking reasons. Browse keeps 64 px. All have a 1 px inter-row gap and 7 px horizontal padding. At rest each row is transparent against
`surface.sidebar`. Every clip view puts a short, subtle separator at the top of each row after the first, inset to the text edge. The separator belongs to that row; suppress it when that row or the preceding row is hovered or selected, so both boundaries of the highlight are clean without painting into a neighbor. Each row must
read as a dense file/media browser row, not a stack of rounded cards. Hover receives a soft
neutral fill. Browse selection may use a 3 px radius because its pale accent surface is transient; Home, Review Queue, Editing and Export selection uses square corners.
Grow only as required by font metrics.

Home, Review Queue, Editing and Export line one uses 13 px game codes and regular structured metadata, with a 14 px semibold primary mainline or filename fallback. Their second line uses 11 px for the canonical game name (or Unassigned), optional rating and capture-folder name. Browse retains 13 px codes and regular metadata, 14 px bold mainline and fallback, and 12 px details. Export matches Editing card typography, including rich-text codes, metadata, mainlines and filename fallbacks. A quiet folder icon and In project / Outside project text occupy its third line, followed by any blocking reason; retain complete text in the tooltip and accessible description. Separate structured metadata and mainline with a muted ` | ` when both exist. Do not repeat Keep, Discard or Pending as text. Keep the two lines together with a 3 px gap on Home, Review Queue, Editing and Export, or 2 px on Browse, and center their actual rendered height in the row. On Home, Review Queue and Editing, position the text block 1 logical px below its former optical offset and the verdict dot 2 px lower to align it with the visible capture time; keep the Home and Review Queue time at its current offset. Export uses the same text and verdict-dot alignment as Editing. Put the 8 px verdict dot on its own at the left of the text block, with roughly 9 px between the dot edge and text; Home and Review Queue keep a compact relative capture time right-aligned in the row with no overflow control following it. Browse keeps the dot beside line two. Reserve metadata width for the folder and an amber Unavailable label before eliding the game name. Long titles elide based on their rendered rich-text spans; no horizontal scrollbar. Tooltips show the complete title, metadata and source path.

Hover uses `surface.hover` with rounded corners on every clip row. Selection uses `accent.selection` (`#192F36` Dark, `#C9E9ED` Light). Every row for a ranked game has a 3 px left-edge tag in that game's color, inset 8 px from the top and bottom with 2 px right corners. Compact danger selections use the full-height red indicator. Browse danger selections use the danger fill and retain the ranked game tag. Browse also uses a thin cyan outline on the selected thumbnail. The 13 px game-code prefix uses the same ranked color at weight 600 in rows and working titles, with regular muted text for unranked codes. Clip hover and selection fills begin on the library control guide on every page. Browse thumbnails sit 8 px inside that edge. Home, Review Queue, Editing and Export selection and focus boundaries have square corners. Browse keeps rounded right corners. In every clip view, hover and selection fills cover the row's top separator and reach the bottom row boundary. The next row omits its separator while the preceding row is active. Both Export membership views retain accent selection. Keyboard focus uses a distinct focus boundary. Use explicit data roles for presentation.

When additional cards exist beyond a visible list edge, overlay a non-interactive 16 px vertical gradient at that edge, fading from `surface.sidebar` to transparent toward the content. The fade sits above card content without consuming layout space and disappears completely at the corresponding start or end of the list. Do not add chevrons or borders. On the first opening of each applicable navigation page, position a selected card that is not first with only the bottom third of the immediately preceding card visible above it. Preserve the viewport on later selection and navigation changes.

Browse uses a 64 px row with an 84 × 48 px letterboxed thumbnail before the two text lines. It shows relative capture time and capture-folder name on line two instead of game/triage text and retains the shared verdict dot. Unavailable adds a separate amber warning icon beside its label. Neutral thumbnails appear while loading or when extraction fails. Content and selection behavior remain governed by main specs §§9.5, 10.1 and 12.2.

Lite reuses the verdict-dot position for an 11 px star in `status.success` on Keep and an 11 px trash icon in `status.danger` on Delete later. Use muted title text and filename fallback for Delete later while retaining the ranked color on its game code. Unsorted uses the existing gray verdict dot.

### Project controls

Export owns project management. Put its project selector, More menu (Rename and Delete), with New project… as the final action in the selector, and shared circle-help icon above a compact project-wide readiness strip and the video. The left pane keeps Assigned / Available, availability, search and primary filters above the list; Dates reveals the date grid, and Clear filters belongs beside filter utilities. Place contextual selected-clip actions and a Bulk actions menu below the list. The detailed composition is defined in §6, Export and Games. Use shared catalog-confirmation styling for large matching removals. Without a selected project, creation and help remain available while membership/export actions are disabled.


Clips, Games and Projects filter menus share the Editing Projects menu's checkmark renderer: a 16 px Lucide check centered in a 24 px leading column, with 4 px on either side, the same 2 px optical downward offset, and labels beginning 8 px after the column. Keep an 8 px trailing text inset and the shared 6 px vertical item padding. Reserve the columns through shared menu styling and suppress Qt's default checkmark gutter. Filter menus have no vertical divider or trailing collection-icon column; retain those Editing-specific decorations. Checked, unchecked, hovered and disabled rows use shared theme colors and typography.

Editing places a single Projects menu after Change game on the existing verdict row. Its checkmarks control current-clip membership. Right-click enables collection into one project, shown by a right-aligned Lucide refresh-cw icon on that project row and a cyan outline on the Projects button; another right-click on the same project turns Auto off. Preserve native menu interaction and shared hover and selection colors. Draw a 16 px checkmark centered in the existing 24 px column with 4 px space on either side: the item’s left edge and a vertical divider are symmetrical across the checkmark. Offset the checkmark 2 px and the collection icon 1 px below vertical center for optical alignment with the adjacent text. Project names start 8 px after the divider. The collection icon has the same 8 px inset from the right edge, with 8 px between it and the name. Reserve these columns through item padding, without adding Qt’s checkmark gutter or widening the popup outside its item rectangles; row highlights span the full item width up to the popup border. Tooltips describe the gestures and collection state. The working-title row has no destination or Auto widgets. No new Editing rows are added.

Export places Editing's shared icon tools on the existing right-aligned transport row beneath the timeline: Set In, Set Out, Clear range, Share, a 1 × 20 px vertical divider, and pencil Edit clip…. Match Editing's icons, tooltips, dimensions and spacing. Reuse the reserved inline range-warning slot, error typography and warning icon; completed Share uses the shared success state and active Share uses the existing spinner. No extra control row is added.

Export preview titles match Editing's widget font and rich-text title roles, including filename fallback. Source filenames use plain secondary text. Membership, verdict and row selection are separate visual/accessibility states. Keep blocking reasons legible in tooltips when row text elides.

Export's From/date and Through/date pairs use a shared grid with stretching input columns, shared spacing and natural label widths; do not measure or fix input widths. Availability is controlled beside the membership-view selector; there is no checkbox row below the dates. Reuse Editing's shared ghost-input renderer for the inferred year prefix, using `text.muted` for the decorative year/hyphen and the normal primary text for entered month/day. Preserve the native text baseline, selection and clear-button alignment; reserve the clear button's space when painting ghost text. Do not add decorative leading zeros to month/day.

Put the estimated export-size label immediately left of Export… in the existing bottom action row. Right-align the row with layout stretch, vertically center the label and button, and use the shared secondary-text role and storage-size formatting (two decimal places, binary GB). Preserve shared spacing and the player's available height; do not add a separate estimate row or fixed label widths. Functional estimate scope follows main specs §16.

Export setup is an application-owned modal dialog with unboxed Destination, Filename format and Folder organization sections. Separate the game selector from an inset live filename preview, and keep filename-rating inclusion independent of Flat / By rating folder organization. The footer repeats Ready count and size, shows compact validation feedback, and prevents submission when Pending or Blocked members remain. Game code, Rating and Tag share the first natural-width checkbox row without scrolling. The leading `[TAG]` preview placeholder uses the shared `tag_preview` token (`#887344` Light / `#B5A16A` Dark), a subdued gold relative to library tags. See §6 for spacing and typography. Export uses the primary role; Cancel and folder selection remain secondary. Match shared disabled, focus and hover states.


## 4. Sparse-page composition

### Home / Capture folders

Place **Capture folders** and the folder/clip totals in the panel heading. Each folder is a
raised `surface.raised` card with a 1 px `border.panel` outline, 2 px corners and a 6 px gap
from the next card.
The selected card uses an `accent.default` border and a 7% accent tint over `surface.raised`.
The folder path is primary. Scanning state, total clips and folder size are secondary.
Show each game count in a `surface.raised` chip with a 1 px `border.panel` outline, 2 px
corners, 6 px horizontal padding and `text.secondary` text. Elide at the right and retain the
complete list in the tooltip. In Lite, wrap chips onto more rows as needed, using the same measured layout for size and paint. Preserve the final path component where it fits and retain paused status and source markers. Show newly discovered clip size in the same cyan accent as new
clip counts. Show per-game removed-entry counts since launch in `status.danger`, next to the
corresponding game count. Align labels and values consistently. Keep the explanation tertiary
and allow it to wrap.
Place Games… immediately after Add folder… in the capture-folder control row. Give all
four controls the same outer height and padding. Add folder… has a slightly brighter neutral
surface (`surface.prominentNeutral`), a 1 px `border.default` outline, semibold primary text,
and an `accent.default` folder-plus icon. Its hover uses a soft accent fill and cyan border;
keyboard focus uses the focus-colored border. At rest it must not resemble a selected control.
Games… and Rescan retain the ordinary neutral button treatment. More… is a text-only
ghost action with secondary text, a transparent resting border, and a quiet neutral hover.
Keep its menu indicator hidden and its accessible tooltip describing folder actions.
Stack eligible recorder suggestions above the folder list in registry order, with their left text aligned to folder-row text. Use the folder rows' semibold primary role for the announcement and their smaller secondary role for the elided path. Place Add and × at the right using ordinary neutral controls.

### Review Queue

Use the available center column with the shared 12 px panel inset, preserving the library width. Show **Review Queue** or **No review in progress** in the docked strip. Show the pending count and sort direction on its right only when no review is active.

The inactive queue stack fills the available vertical space with a 160 px minimum. Draw its 44 px column with linear clip heights, a 1 px panel-colored gap between segments and at least 1 px for each Mixed sub-run. Use the shared seven-color game palette in rank order, Other gray and the Uncategorized 45° hatch with approximately 3 px stripes. Reuse these colors for the composition bar, chips and table swatches. Label segments at least 13 px tall. Center labels vertically with a 13 px semibold primary game name, secondary count and right-aligned 12 px muted capture span. Use one month when both endpoints share it. Keep the empty queue neutral and show its empty message beside it.

For First N, tint the included portion with approximately 6% `session.scopeOutline` cyan, add a 2 px left edge and draw a 2 px cyan cut across the queue and labels. Use a semibold accent chip with a pointer at the cut's right end and a vertical resize cursor on its drag targets. All extends the tint to the bottom. Selected uses 4 px cyan ticks at least 2 px tall beside the bar and a label at the last selected position.

Place the 14 px semibold **This review** heading beneath the stack, with its muted capture-date span right-aligned. Use a 10 px composition bar and compact game chips below it. Keep the Scope label, the three scope buttons, count field and right-aligned primary Start review action on one row.

In the active state, replace the stack, summary and scope controls with the existing progress block and **End review**. Draw its square-cornered bar in frozen review order with equal segments and no gaps. Keep is green, Discard red, Pending muted gray and unavailable sources use striped warning yellow. Put the semibold cyan processed chip at the trailing edge of the rightmost decided clip, including when pending clips precede it, or at the left edge when no clip is decided. Keep the pointer attached to that position while shifting the chip body inside the bar's bounds. Show exact labeled verdict counts beneath the bar and a yellow Unavailable count when needed. Unavailable decided clips still count as processed. Keep the numeric current position in Editing.

Separate the **Games** heading and table from either setup state with a 1 px divider. Use a 14 px semibold heading, consistently aligned numeric columns, an elided game label with a tooltip, and 90 × 6 px Processed bars. Mute rows with zero in review. Emphasize **All games** and use a semibold cyan or theme-appropriate teal In review count. Keep the initial five rows compact. Expanded rows scroll inside the table area as needed, leaving the scope controls and total visible. Use muted text for period exclusions and the empty-period message.

Empty space is valid on both pages. Content should be anchored to shared page edges and grouped
with intentional widths so it does not appear accidentally stranded in the upper-left corner.

## 5. Video and playback controls

Reuse [Player](../src/dfsorter/playback.py) across Browse, Editing and Export. Do not build separate transport variants for equivalent actions. Browse adds a pencil **Edit clip…** action after Clear range and before its trailing fullscreen action. Both use shared icon-tool-button styling and accessible names. Fullscreen uses maximize to enter and minimize to exit. It retains the existing player widgets and moves timeline and controls into a bottom overlay anchored to the video edge. A compact top overlay shows the current working title near the top edge, with 8 px top and 24 px left padding. Its black background fades vertically to full transparency slightly below the title, including when the title wraps. Size its metadata and game code at 17 px, mainline at 21 px, and tag at 20 px; use player-chrome text colors and retain the existing player-chrome game-code weight. The bottom overlay is fully transparent, with no extra space above the timeline widget. Keep near-white text in both overlays. Fade both overlays in over 60 ms when revealed by playback, seeking, mouse movement or focus changes; fade them out after 1.7 seconds of inactivity, including while paused, and hide them while the application is inactive. Centered playback, seek and volume feedback uses a 112 px translucent dark circle and 52 px near-white icon, then fades out. The volume percentage uses a lightly translucent rectangle, 88 px wide and sized to the line height of the shared bold 26 px font plus 8 px of padding above and below, centered at one fifth of the video height and fading with the volume icon. Surrounding UI and outer padding remain hidden.

```text
Video surface                                     [expands]
Timeline with playhead and I/O markers
Previous Play Next Mute Volume Time   >>>   Set In Set Out Clear [page actions]
[Status only when populated]
```

Video absorbs available height; timeline and transport remain compact. The native black video
surface uses libmpv's display-corrected aspect ratio and is centered within a
`surface.canvas` container. The surface must fit rather than crop or stretch, so player-added
letterbox/pillarbox regions become application canvas while black pixels encoded in the video
remain untouched. This behavior applies to landscape, portrait, square and unusual source
resolutions. Transport/audio/time form left group; range/page actions form right group. Both
occupy same row beneath timeline. Editing separates Share/range controls from Add to project
+ Next with subtle 1 px vertical divider, 20 px tall. Group boundaries use separators;
individual buttons do not each need dividers.

Center `>>>` in middle grid column with equal stretch on side columns. Reserve its horizontal slot while hidden; do not add indicator row or change video height. Use bold shared small font and animated accent highlights across three glyphs. Existing `QTimer` runs at 120 ms only during active hold, then stops/resets. Hold activation/cancellation and playback restoration follow main specs §13.2.

Status messages wrap when populated and collapse when empty. Keep transition/loading presentation consistent with main specs §9.1; never leave blank status row between transport and title.
Page and clip loading covers use the workspace surface so the covered area blends with the surrounding page. Export clip loading covers only its video surface, preserving project controls, readiness, titles and library controls during Assigned / Available switches. Apply the display-corrected video geometry after the preview frame and a valid display size are ready, then warm the native surface with its visible region clipped before revealing the page. Allow at least 100 ms for each player's first native show; later clips wait two display refresh intervals. Errors and missing sources reveal without this delay.

Batch visible layout and window-state changes during transitions. Native video surfaces can remain visible while Qt widget updates are paused. For fullscreen entry and exit, use a solid black transition surface while settling window geometry, pane sizes, video and controls; reveal the destination only after its first settled paint. Do not replace live video with an SDR screen capture during the transition; it changes the appearance of HDR playback. Page and clip transitions likewise reveal prepared content together.

## 6. Below-video information and forms

### Shared composition rules

Treat symmetry as shared edges, balanced groups and deliberate spacing, not equal width for unrelated controls. Align labels, field starts, field ends and adjacent actions through layout rows/columns. Give expanding content stretch; keep utility buttons compact. Use logical pixels and font metrics, not physical-screen measurements.

Keep title and source filename together. Working titles wrap; clip-card titles elide. Separate metadata and mainline with ` | ` only when both exist. Descriptions occupy separate wrapping row when populated; do not force them into title text. Optional tag/description content must not leave blank lines. Preserve page-specific fallback content while matching semantic font/color roles.

Use margins/spacing for gaps, never newline padding or empty labels. Use subtle horizontal divider at meaningful section boundary, such as identity → form; avoid framing every field. Do not insert manual `<br>` or paragraph breaks solely to imitate spacing. Wrap long text naturally and split distinct form groups into rows; retain explicitly specified Browse row arrangement.

### Browse reference

```text
Working title, wrapping                                          [Delete source]
Source filename
-------------------------------------------------------------------------------
Custom title   [spans output folder + picker + Share label + selector          ]
Output folder  [expanding input                    ] [picker] Share [140 px   ]
               [10 px explicit gap before I/O summary]
Range summary
Encoding hint                             [Picture tag] [HDR → SDR] [Share]
```

Diagram describes relationships, not character-width dimensions. In [BrowsePage](../src/dfsorter/browse.py), title action aligns top with wrapping title and uses 12 px row gap. Form uses shared `QGridLayout` columns, 6 px horizontal / 10 px vertical spacing. Custom title spans columns 1–4. The folder occupies expanding column 1, picker 2, Share label 3, selector 4. Share label has 12 px left inset. The title input right edge aligns with the selector right edge through the grid.

Full Browse uses a 240 px folder minimum and a 140 px selector width (§10.1). Preserve the 10 px explicit gap before the range summary in addition to layout-managed spacing.

Video remains the dominant visual element. Below it, the working title is primary; source/file
information and Share controls are secondary; codec and explanatory text are tertiary. The
tertiary tier must not compete with Share or Delete. Playback uses the same neutral ghost-icon
language as the rest of the application, while the seek/progress role may retain teal.

In Lite, place a full-width **Clip** panel and separate full-width **Share** panel below
Preview. Put the ellipsis ghost action in the integrated Clip heading. Use 12 px panel body
padding on all sides and 8 px between rows in Clip and expanded Share. Clip's title
row pairs the shared 13 px game-code treatment with a stretching, 15 px semibold inline title
in the primary text color, with 6 px between the code and the field. Keep the fill
and 1 px border transparent at rest, with a muted **Add a title** placeholder.
Place a muted 14 px pencil 6 px after the title or placeholder and pin it inside
the right inset for long titles. The pencil takes mouse clicks and focuses the
title at the end of its text. Hover uses the default border and control fill.
Focus hides the pencil and uses a 2 px focus border with compensating padding
to preserve text alignment.

Below the title, show the source filename in secondary text and a three-segment
**Unsorted · ★ Keep · Delete later** switch with U, K and D hints inside the segments.
Inset the three controls by 4 px with 3 px gaps in a 40 px tall switch. Each segment takes its content width (icon, text and key hint group with 4 px vertical and 12 px horizontal padding) and the switch hugs the segments. Center the 14 px star and trash icons on the label’s cap height and distinguish checked Unsorted, Keep and Delete later with neutral, green and muted red fills.
Keep just the title row in the Clip body while Share is expanded.

The Share top row targets 44 px. Align the integrated Share heading, range, arrow, folder, separator and effective filename on one text baseline. Vertically center the heading icon, Share button and 16 px chevron. Elide the folder in the middle and preserve the full path
in its tooltip. When space shrinks, preserve the last folder segment with a leading
`…\` before eliding the filename. Elide that segment on the right if space is still
tight. Preserve the full filename in its tooltip and keep Share and the chevron visible.
The Share picture tag is a 20 px rounded button on the existing row. Place it after the range and before the arrow in Lite, immediately left of Share in Full Browse, and on a **Picture** row under **Share** in the Editing and Export dialog. Use the shared live palette, with a neutral fill and border for Original and accent-soft fill and accent outline for adjusted pictures. Center the visible capitals and digits within the tag. Show the choice, output dimensions, and a trailing 12 px chevron-down icon in the tag text color, with a 6 px gap. In Lite, shrink the folder and filename first, then hide the dimensions if needed and retain them in the tooltip. If the picture choice still needs more space, show only the selected time span and keep the full range label in the tooltip and accessible name. Hide the arrow when no folder or filename text fits alongside it. Restore the full range label and arrow as space allows. Keep the minimum window width and header height. The tag opens the same checkable menu with a click, Enter or Space, and does not toggle the Share panel. Hide it during inspection or when there is no available adjustment. Disable it while Share is active for the clip.

The informational **HDR → SDR** capsule follows the picture tag wherever it is visible. With no picture tag, it follows the range in Lite, precedes Share in Full Browse, or occupies the dialog's **Picture** row by itself. Use a fully rounded 20 px capsule with a 1 px border and text in the live `hdr_label` color and the same color at 14% opacity for the fill. Share the picture tag's cap-height alignment. Keep the surrounding cursor, omit a Tab stop and hover or pressed styling, and let clicks on the capsule toggle the Lite panel. In Lite, shorten the capsule to **SDR** after compacting a selected range to its times and before eliding the picture choice. Keep the full accessible name and restore the text in reverse order as space allows. In Full Browse, let the encoding hint wrap if needed to preserve the minimum pane width.

Set the filename in 12 px JetBrains Mono with
Consolas as a fallback. Mute the `.mp4` suffix and the **No title** placeholder.
Align the filename and suffix to the same text baseline as the surrounding labels.
In the expanded body, fit the shared secondary label column to the widest of
**Folder**, **Range** and **Saves as**, with 12 px between the column and the
controls. Let the folder input stretch beside the picker. Give the
range selector 150 px and place the timing summary beside it. Put the pencil and
conditional reset action next to the filename or its inline editor. Use muted
12 px text for the HDR summary and encoding line.

The Lite Browse library footer uses one row under the list, with the muted marked count left
and the danger **Delete marked…** action right. Collapse the row when the count is zero.
In the Recycle Bin preview, keep the space-recovery note muted above the confirmation buttons.

### Editing reference

```text
Working title, wrapping
Source filename
Triage / game / project status
[Keep] [Discard] [Pending] [Change game] [Projects]
Rating stars [Clear]                                                 [Help]
Structured metadata
[Description when populated]

Command area: intentional separation from clip information
[Recent command history when populated]
Wrapping shortcut hint
[Command input spanning center]
Command feedback
Field checklist
```

The field checklist includes a right-aligned cyan tip with a small info icon. Field markers, tip text and tip icon share the Settings-selected 11, 12 or 13 px size, defaulting to 12 px. Keep the tip beside the field chips with a 12 px gap when the current field text and the longest configured tip fit together. At narrower widths, place the tip on its own line above the chips with a 4 px gap and let long tips wrap. Recompute the layout as the field text or selected size changes.

Retain bottom command area within center column and full-height left list. The command-area top margin is `8 + fontMetrics().lineSpacing()` logical pixels: intentional separation, not empty content bug. The wrapping shortcut line uses the 11 px tertiary helper role so it reads as reference rather than task content. Keep it to the core workflow: Space Play/pause, I/O Range, Enter Metadata, Shift+Enter Verdict + next, and ? All shortcuts; atomic Editing substitutes Shift+Enter Save and return. Keys use semibold primary text and actions use muted text. Feedback line and checklist reserve enough height to prevent baseline jumps. Put the range warning immediately left of Set In and Set Out in the player controls row and retain its slot when valid. Do not apply empty-row collapse indiscriminately to these reserved elements.

Triage/rating groups remain compact and left aligned; help action anchors right. Projects follows Change game on the verdict/game row and combines membership checkboxes with right-click collection. In ordinary Editing, place the secondary Remove from review button immediately after Projects on that same row, using shared button typography and spacing. Hide it in atomic single-clip Editing. The Projects button's active collection state uses a static cyan outline; the menu marker uses the shared Lucide cycling arrows at the right edge. Atomic Editing retains staged membership controls but disables collection changes, with the collection marker muted. Description uses selectable plain text on a separate row. Functional behavior and field availability follow main specs §13.

The visual order is video, playback, working title and source context, triage/game/project status,
rating, structured metadata and description, then the separated command/help region. Keyboard
hints and technical explanations remain readable but tertiary. Rating stars retain the dedicated
gold semantic family. Compact clip-list labels use their separate five-step scale and always
retain the explicit `R1`–`R5` text cue.

Atomic single-clip Editing preserves this composition. Put compact **Save and return to clip** and red **Revert** actions on the working-title row, aligned to its top/right edge. Replace the bottom-right cyan rotating tip with a static warning using the shared warning color and a leading warning icon. Hide Add to project + Next; disable Previous/Next; Undo/Redo applies to staged clip actions. Membership checkboxes remain available in the compact Projects menu; right-click collection changes are disabled. Global project management belongs to Export.

Editing already has enough rows, and every existing row serves a specific purpose. This applies to both queue-based and atomic single-clip Editing. Do not add rows for formatting, grouping, spacing or relocating controls: additional rows reduce the video player's height. Reuse the existing rows, compact spacing and inline controls while retaining their semantic purpose. New functional requirements that cannot fit the established composition require an explicit layout decision before introducing another row.

### Export and Games

Export retains the shared two-pane workspace and dominant player. Its controls must not impose a wider sidebar minimum than Home/Browse/Editing; preserve the shared splitter width during navigation, including with inline dates visible. Its navigation toolbar puts the **Assigned / Available** selector and icon-only unavailable-source toggle together, then search and game/verdict/sort filters. Keep existing selector count labels, middle elision and full-label tooltips. Place **Clear filters** and the optional active readiness scope beside search. Below the primary filters, **Dates** expands the From/Through fields directly to its right in the same row, preserving toolbar height. The Dates control indicates active bounds even while collapsed. Add a trailing 14 px chevron, right when collapsed and left when expanded. Use the shared compact-disclosure style (4 px vertical / 7 px horizontal padding, 18 px content minimum). Keep the expanded date container transparent to the navigation toolbar. Center the label/icon group together with a 2 px gap and balanced edge space; changing direction or keyboard/mouse focus must not change button width or row height. Keep the same 1 px border thickness for focus. Once opened, the drawer stays open through view changes, filter clearing and control reloads until explicitly collapsed. Keep the shared icon-toggle dimensions, hover/focus states and checked outline.

Place **Add selected**, **Skip selected**, and **Remove selected** in a contextual footer below the list; hide that action row without selection. Omit the count suffix for one selected clip; retain it for multiple clips. Identify A/S/R in tooltips. The optional **Export hotkey labels** Appearance setting renders bracketed letters only on these Export actions; default it off and use a shared Export preference group with secondary explanatory text. Keep result count and the **Bulk actions** menu below it, with a compact 4 px gap between the footer rows so the list retains more height. All matching actions live in this menu, not beside filter/reset controls. Show this footer only in Export.

Above the player, use a shared 13 px semibold project selector and popup with middle elision; **More** contains Rename and Delete; New project… is the final action in the selector, followed by the existing help icon. Restore the last selected project, falling back to the first alphabetically; display the nonselectable Choose project… placeholder inside the selector only when no projects exist. The readiness strip uses natural-width clickable counters with 1 px vertical / 4 px horizontal padding and symmetric 8 px external gaps above and below; remove the Export player’s extra top inset. Zero/Ready counters retain transparent resting surfaces. Ready uses semibold primary text, zero counts muted text, nonzero Pending/Blocked semibold text with warning/error tinted fills and borders. Disabled counters retain transparent backgrounds and borders with gray disabled text. Their tooltips state that these clips prevent export. Retain visible keyboard focus, hover and active-category states. The bottom-right Ready count and size summary sits beside the primary Export… action.

The export dialog uses three unboxed sections: **Destination**, **Filename format**, and **Folder organization**. Use shared 13 px semibold form headings, regular input labels, 12 px preview/secondary text and 11 px helper text. Space sections by 16 px, related controls by 8 px, and labels immediately preceding fields by 4 px. Include in filename and Live filename preview use the same 13 px semibold form-heading role as the main dialog headings, with 12 px above and 8 px below. Destination is one path/picker row. Filename format has a separate game-name/code selector, Include in filename checkboxes, and an inset read-only preview with no dropdown arrow. Prefix and project-wide rating share the first checkbox row; remaining fields flow naturally with 8 px gaps. Preserve semantic mainline underlining and middle elision in the preview, with full text in its tooltip. Hide outgoing game controls immediately. Folder organization reuses the shared exclusive segmented controls for By rating / Flat (By rating first and default), with a secondary explanation beneath. Keep segmented focus borders uniformly 1 px on all edges, including pressed states and the first segment. Avoid nested outlines.

The dialog footer shows an amber inset notice headed **Export unavailable** for Pending/Blocked members, naming their counts and required resolution; ready projects omit this notice. Other submission errors appear immediately above the summary. Then show Ready file count and estimated original size, nonzero Discard exclusions, the whole-file-copy helper, and right-aligned Cancel / Export actions in that order. Empty error/exclusion rows collapse. Use existing theme roles and shared styles; no Export-only palette or bespoke font scale. Keep long labels and warnings readable at narrow widths and display scaling.

Games uses a game list in the left pane. Each saved row shows a muted source marker at the right of the code line. Only YAML-backed games show field counts and YAML file sizes.

YAML-backed games use compact Identity, Fields, and Title & review tabs in the center. The
single Save action is primary; Revert, Reload and row actions remain secondary. Keep structured
tables legible in Light and Dark without adding decorative cards merely to occupy space.

In Lite, show a Game identity panel with the selected name as its content heading. Use shared aligned label and value columns for configured and learned games. Render read-only values as selectable quiet text, keep every alias and show a dash for an empty list. Only the learned display code uses an input surface. Retain the source, clip count when available and the learned Merge into… action. Place **Built-in games include title fields, which are edited in Full mode.** in the shared secondary-text role for configured games.

Learned games use an unboxed form with the same input and label typography and compact row spacing. Keep aliases in a read-only list and place Merge into… and Add fields… together under the form.
After a successful save, the action shows **Saved** with a leading checkmark and uses the shared success colors while disabled.
Place the **Open YAML folder** split button immediately before Revert in the footer.
Match Revert's neutral styling, height, text alignment and interaction states. Use a
trailing chevron and divider for the menu section. Show pending external changes and
**Updated from disk** in the existing secondary status line above the footer. Learned games
have no footer and show the same line below their tabs.
The center Games panel uses the shared Games strip. Align it with the Home and Review Queue
strips. In FULL its right side holds **Edit with agent (external)**: a 26 px `surface.raised` button with a
`sparkles` icon, semibold 13 px primary text and a 1.5 px outline running from `agent_start` to
`agent_end` (Dark `#43B6C3` → `#A897F0`, Light `#087F8C` → `#6B57C8`). The soft glow is painted in
a 5 px margin inside the widget, so the button fills the 36 px header and never changes size.
Its visible right edge keeps the
15 px heading inset, and the glow margin extends past it. Keyboard focus replaces the outline with the shared 2 px `focus` ring. Amber stays reserved for
focus, and Save stays the page's main action. The panel it opens is about 520 px wide, with 16 px
outer padding, 8 px spacing, a pane heading, form-heading label, helper and secondary text, the
shared warning color for the unsaved-draft line, a link-style **Open agent guide** and a primary
**Copy prompt**. The Games navigator uses the sidebar strip and search toolbar described in Left pane.
Align search with game-row content and preserve the shared list-row and selection styling.
New game uses a compact application-owned modal dialog with Canonical game name and Display code inputs, concise muted requirements, an inline error, and right-aligned Cancel / Create draft actions. Reuse shared form typography, 16 px outer padding, 8 px spacing, and the primary action role. Temporary game rows reuse the existing list delegate, displaying the name above code · field count · Unsaved; update the count as fields change, and select and reveal the new row immediately. Discard removes it; Save replaces Unsaved with YAML size.

Game fields Revert changes in place to a red Confirm revert button while confirmation is armed, using the shared danger role. Outside interaction restores its secondary appearance.

Title & review uses a single expanding field table with numbered drag grips, field labels, title checkboxes, and shared Review combo boxes (Hidden / Shown / Suggested). Keep equivalent controls aligned, show a drop indicator, and support Alt+Up/Down reordering. Mainline, rating and tag offer only Hidden / Shown; rating/tag title controls are disabled. Place labeled sample-title and empty-checklist previews beneath the table, using the same typography, colors, title formatting and markers as Editing. Explain drag and keyboard gestures and non-blocking suggestions in wrapping secondary text. Add field follows the New game dialog's shared spacing and typography; built-in choices already present are disabled and grayed out. Custom Type shows localized labels and stores `freeform` and `enum` in YAML.

MAINLINE ONLY Editing uses a persistent secondary label explaining whether the game is unassigned or fieldless, alongside the description syntax guidance. The command background uses `component.commandMainline`: `#F0EAF8` in Light and `#30263F` in Dark, including valid drafts. Preserve the shared focus outline and incomplete/invalid/saved borders. Other command modes retain their existing colors. This mode applies equally to queue-based and single-clip Editing.
Game fields tables use consistent header typography regardless of column selection. Brief
wrapping notes beneath tables use the shared secondary-text role to explain command syntax.
Give structured tables space for at least three rows and at most 12 rows before they
scroll. Size leading columns to their contents on load with the header width as a
minimum, then allow manual resizing. Stretch the final column. The Fields list starts
at 180 px on its first show, has a 140 px minimum and can be resized with the splitter.
Put the shared circle-help button at the right end of the Type row for ordinary fields.
Selection can highlight multiple cells within one table at a time. Empty table space
and clicks outside tables clear the selection. Row action buttons retain it. Clicking
a selected cell opens its editor. Double-clicking
empty table space adds a row and opens its first cell for editing. Adding a row or
starting cell editing reveals the complete row height in both the table viewport and
any enclosing scroll area. The first keystroke in an active editor restores that
visibility after manual scrolling; focus and entered text stay in the active cell.

### Welcome and guided tour

Use a window-sized black dim layer at alpha 150/255. The welcome card is centered, frameless, and 520 px wide. Use `surface_panel`, a 1 px panel edge at alpha 30/255, 2 px corners and 12 × 2 px accent ticks at the top left and bottom right. Keep 16 px insets and size the height to the content. Use a 17 px semibold title, 13 px wrapping secondary introduction, and 12 px secondary note. Space the introduction, folder box, add-folder link, note, and action row by 10, 14, 12, 8, and 18 px respectively. Extend the recessed folder box 6 px beyond the text column on each side and inset its content 12 px. Use one recessed row per eligible recorder, with the path and brand badge on one line. Align the path and detection hint beside each primary folder action. Separate consecutive rows by 6 px. Place **Skip setup** on the left and **Start the tour** on the right. Folder dialogs open above the card.

The tour uses the same card styling, with a 380–420 px width and a 32 px `surface_panel_header` strip. The strip carries a 14 px semibold title and a right-aligned 12 px secondary step count. Wrap the 13 px secondary body. Set the footer with **Skip tour** on the left and neutral **Back** and primary **Next** or **Done** on the right. Cut a hole in the dim layer 4 px beyond the target on each side and draw its 2 px accent ring with 2 px corners. Place the card to the right, above, below, or left in that order as space permits. Keep the card within a 12 px window margin and clamp the 8 px pointer along the card edge. Recompute the cutout and placement as the page or window geometry changes.

For a step that highlights multiple controls, draw one spotlight around the bounding rectangle of the controls with the same 4 px inset from its edges to the ring.

Use the same wrapping 12 px muted style as the thumbnail note for a secondary line in a tour step.

## 7. Qt implementation patterns

### Shared styling and text

Use `theme.role()`, `theme.font()`, `theme.title_styles()`, `widgets.tool()` and `widgets.icon()`. Match widget font and rich-text spans together; matching only `QLabel.font()` misses embedded sizes/weights/colors. For rich user content, escape text before insertion. Set `Qt.TextFormat.PlainText` for literal descriptions/filenames and explicit `RichText` for formatted titles. Use `setWordWrap(True)` where text may grow.

Reusable appearance belongs in theme/shared component, not new local stylesheet. Existing local exceptions do not establish new defaults. Lucide source library is `node_modules/lucide-static/icons`; vendor only used SVGs into `resources/icons`, retain license, load on demand through `icon()`. Do not bundle whole library or access node_modules at runtime.

### Small icon rendering

Small icons, especially the 11–13 px Editing tip and notice icons, require inspection at their actual display size. Rendering a larger source improves sampling but cannot restore detail that does not fit into the final pixels. These requirements govern shared rendering and custom-painted consumers:

- Select or render the bitmap for the destination widget's current device-pixel ratio (DPR). Do not rely on an application-wide or implicit DPR when extracting a pixmap: on mixed-scale monitors it can select a bitmap for a different screen. Pass the destination DPR through the shared rendering path, keep the pixmap's DPR metadata consistent with its physical dimensions, and refresh cached consumer pixmaps when the destination screen or DPR changes. Cache selection must account for logical size, DPR, theme and icon state.
- Downsample the supersampled source to the final physical pixel dimensions for that destination. Avoid subsequent reduction or enlargement of the cached bitmap during painting. For example, a 12 logical-pixel icon at 100% needs a 12×12 physical-pixel bitmap; selecting an 18×18 bitmap for another screen and reducing it again adds filtering. Increasing the initial supersampling factor does not correct this mismatch.
- Use a reduction filter that integrates source pixel coverage, such as Qt's `QPixmap.scaled(..., SmoothTransformation)`. A `QPainter.drawPixmap()` reduction with `SmoothPixmapTransform` can undersample fine details even when the source is supersampled; the info dot and warning punctuation must survive in the final bitmap. Verify those details rather than treating the presence of a smooth-rendering flag as evidence of quality.
- Align the final bitmap origin to the destination's physical pixel grid while preserving the intended optical alignment. Centering with `(row_height - icon_size) / 2` can produce a half-pixel origin; integer logical coordinates also need checking at fractional DPR. Account for the painter's final transform. Smooth bitmap filtering at a fractional origin can spread already-antialiased edges over additional pixels. Distinguish bitmap placement from vector stroke alignment; do not apply a blanket half-pixel offset or disable antialiasing as a universal fix.
- Evaluate stroke width and internal detail at the specified size. A Lucide SVG with a 24-unit viewBox and a 2-unit stroke has a 1 logical-pixel stroke at 12 px; its circle, dot and short lines can lose contrast through antialiasing and repeated filtering. Correct DPR selection and placement before considering artwork changes. If legibility still fails, use a simpler suitable Lucide glyph or a reviewed shared optical adjustment; changes to prescribed sizes or approved styling require coordinated specification/theme updates.
- Verify the final painted widget, not only the SVG or intermediate bitmap. Inspect at 100% and, when changing scaling behavior, 125%; follow the review checklist's scaling limits. For changes to DPR handling or caching, also check screen transitions with different DPRs, using a focused simulation if necessary. Confirm that resizing into odd and even row heights does not introduce avoidable blur, and compare relevant theme and control states. Judge legibility at native size; enlarged pixel inspection is diagnostic evidence only.

### Align through layout, not measured guesses

Illustrative pattern; `label`, `title`, `folder`, `picker` and `mode` are existing widgets:

```python
form = QGridLayout()
form.setHorizontalSpacing(6)
form.setVerticalSpacing(10)
form.addWidget(label, 0, 0)
form.addWidget(title, 0, 1, 1, 3)
form.addWidget(folder, 1, 1)
form.addWidget(picker, 1, 2)
form.addWidget(mode, 1, 3)
form.setColumnStretch(1, 1)
```

Use actual Browse grid for its additional Share label and fixed-width constraints. Set outer margins once; nested layouts should not accidentally double padding. Use `QSizePolicy` and layout stretch to express growth. Font metrics and wrapping take precedence over arbitrary fixed heights. Do not cache input widths before Qt completes layout, or repeatedly force geometry from resize handlers when shared columns suffice.

### Collapse empty content; reserve intentional slots

```python
def set_status(label, message):
    label.setText(message)
    label.setVisible(bool(message))
```

Initialize empty status labels hidden. `clear()` removes text but does not hide widget: remaining size hint/layout spacing can create blank line above title. Check nested margins, spacers and rich-text paragraph breaks when diagnosing gaps.

For `>>>`, retain hidden size inside existing transport row:

```python
policy = indicator.sizePolicy()
policy.setRetainSizeWhenHidden(True)
indicator.setSizePolicy(policy)
indicator.hide()
```

This retains both widget dimensions; existing transport row already owns vertical height, so no extra row is introduced. Apply only where stable geometry requires reserved slot, such as fast-forward indicator or range warning. Ordinary empty status and optional description rows collapse.

### Inspect final geometry and scaling

Let Qt process layout before comparing positions. Compare edges in same coordinate space using `mapTo()`; inspect rich-text formats as well as widget fonts. Use `QFontMetrics` for painted text, elision and hit-area sizing. Keep device-pixel-ratio handling inside shared icon renderer. Window resize and display scaling are separate checks; neither substitutes for other.

## 8. Feature and review checklist

- Read main specs, this guide and closest Browse/Editing counterpart before changing UI. Reuse shared components; flag unrelated inconsistencies separately.
- Compare equivalent typography, rich-text spans, colors, icon sizes, baselines and field edges. Confirm intentional exceptions remain page-specific.
- Inspect populated/empty titles, filename fallbacks, tags, descriptions, errors and unavailable sources. No accidental blank status rows or empty paragraph spacing.
- Exercise normal, hover, pressed, checked, selected, keyboard-focus and disabled states; retain text/shape cues beyond color. Check rating hover/clear and multi-selection where supported.
- Check `>>>` activation/cancellation, range warnings and command feedback without unwanted vertical jumps. Verify adjacent clip cards and narrow panes.
- Check short, long and mixed Chinese/English text; wrapping in detail panes, elision/full tooltips in cards, and visibility of bottom actions.
- Compare normal/maximized windows at 100% scaling for affected components. Check 125% only when a change specifically affects display scaling; do not run 150% verification. Inspect representative menus/dialogs when shared styling changes.
- Capture the same representative populated, empty, focused, disabled and selected states in Light and Dark. Check System mode against both operating-system appearances and verify live system changes. Theme switching must not leave stale icons, rich-text colors, custom-painted controls, menus or already-open dialogs.
- Audit contrast for ordinary text, secondary text, focus boundaries, selected items, destructive states and unavailable warnings. Do not approve a palette solely from isolated swatches; evaluate colors on their actual adjacent surfaces.
- Run smallest relevant existing checks for UI edits, using isolated catalogs/generated media where needed. Broaden only for concrete impact. Documentation-only changes need diff/link review, not runtime tests.

Existing checks include `test_browse_form_alignment_and_title_style` and `test_browse_layout` in [UI tests](../tests/test_ui.py). [Visual fixture script](../tests/visual_design.py) supplements inspection and captures Browse, but its captures are not exhaustive acceptance. Screenshots may predate source: verify provenance before using them as reference.
