---
name: dfsorter-game-config
description: Read and edit DFSorter game configuration YAML files (games, fields, values, aliases, prefixes, inference links, title order). Use when asked to add or change a game, weapon, agent, map or other field value in DFSorter.
---
This file is replaced each time DFSorter starts. Copy it elsewhere before changing it.

## Where files live

Edit `configs/games/*.yaml` under the DFSorter root. Each file defines one game and normally uses the canonical game name as its filename. Leave `defaults/` and `configs/default-updates/` untouched.

## File format

- `name` is the canonical game name. `code` is its unique title prefix. Top-level `aliases` are alternative names for the game.
- `command_example` is an optional example shown when the Editing command box is empty.
- `fields` maps stable field keys to definitions. A key starts with a lowercase letter and uses only lowercase letters, digits and underscores (`[a-z][a-z0-9_]*`). `type: enum` requires a nonempty `values` list and accepts only configured values and aliases. `type: freeform` accepts arbitrary prefixed text and can include `values` as shortcuts.
- `multiple: true` lets a field accept an ordered list. The default is a single value. The field key is already a command prefix. Add shorter alternatives under `prefixes`.
- Field `aliases` maps alternate spellings to canonical entries in `values`. Field `links` maps a canonical source value to target fields and their canonical values. For a multiple-value target, use a YAML list. Explicit and already-populated target values take precedence.
- Declare the built-in fields as `kill: {}` and `clutch: {}` when used. Their formats are handled by DFSorter.
- `display_order` lists the fields included in generated working titles. Place `mainline` last when making a new config. `suggested_fields` lists fields marked as suggestions during review.
- Preserve any existing `field_order` and `review_fields` presentation settings. Update applicable lists when adding or removing fields. `field_order` includes all game fields and `mainline`, `rating`, and `tag`. Suggested fields must remain visible.

## Rules

- Keep DFSorter open while editing. It reloads saved files and rewrites the validation report only while it runs.
- Give new games unique names, codes, and game aliases. Codes use 2–6 uppercase letters or digits.
- Keep the canonical name and field keys of existing games stable. Removing a field stops exposing it for new input and keeps existing clip data.
- Match names, values, aliases, and prefixes case-insensitively. Preserve the spelling of canonical values. A value or value alias must be unique across the game and cannot duplicate a field name, prefix, global clip field, or reserved token such as `R1` through `R6`.
- Point every alias to a listed canonical value in the same field. Avoid commas in field alias keys. The Config editor treats commas as separators when saving.
- Use canonical source and target values in inference links and avoid cycles. Keep enum values referenced by links or update the links when removing a value.

## Coach the user

Follow this when no change is requested, or when advice is asked for.

1. Read the selected game's file, or list the games if none is selected.
2. Ask at most three short questions: which games matter, what the clips are for (montage, sharing, finding them again), and what the user would want to search by.
3. Propose a small set of changes and wait for agreement before editing.

Advice to give:

- Start with two to four fields.
- Use `enum` for short fixed lists such as maps or agents, and `freeform` with named values for long or changing lists such as weapons.
- Give long names a short alias people already say.
- Use `multiple: true` only when a clip often has several.
- Use `links` only when one value always implies another.
- Put a field in `display_order` only when it helps in a title.
- Keep `suggested_fields` to what is worth filling in every time.
- Set `command_example` to a realistic line.

A good model is a Tarkov setup with a freeform `weapon` field that has `multiple: true`, the prefix `wpn`, and named values such as `mp5sd` with the alias `mp5`.

Finish with two or three example command lines to type in the command bar.

## Backups

Before the first edit, copy each file to be changed into a new folder `configs/agent-backups/<YYYY-MM-DD-HHMMSS>/` under the DFSorter root. The folder is outside the watched one, and DFSorter never reads or deletes it. To restore, copy the saved file back into `configs/games/`. A file that was newly created has no backup; restoring means deleting it, only when the user asks.

## Games without a YAML file

A game that DFSorter learned from a recorder or folder has no file. To give it fields, create `configs/games/<Canonical name>.yaml` using the exact name and code shown in DFSorter. The learned entry and its clips join the new file on reload.

## Workflow

1. Read the current YAML and back it up (see Backups). Apply the requested change and preserve unrelated entries and comments.
2. Save under `configs/games/` and keep DFSorter open. A running DFSorter normally reloads within about one second. If an unsaved Config draft delays the reload, wait for the draft to be saved or discarded and check again.
3. Read `configs/validation-report.txt`. Check its timestamp to confirm it reflects the saved edit. Fix every listed problem and recheck the report. If DFSorter is closed, the report is written at the next start.

## Updates

DFSorter merges new release defaults into editable game files. When both sides change the same setting, the local value wins and the conflict appears in `configs/default-updates/merge-conflicts.txt`.

## Examples

Add a value and aliases to an existing enum field by extending its current list and mapping.

```yaml
weapon:
  type: enum
  values: [Pistol, Carbine]
  aliases: {carb: Carbine, compact rifle: Carbine}
```

Extend an existing `links` map. `Carbine` must be a canonical weapon value and `Scout` a valid value of `class`.

```yaml
links:
  Carbine: {class: Scout}
```

```yaml
# example: complete game
name: Example Arena
code: EXA
aliases: [exa]
command_example: '3k carb -- final round'
fields:
  kill: {}
  weapon:
    type: enum
    values: [Pistol, Carbine]
    aliases: {carb: Carbine}
display_order: [kill, weapon, mainline]
suggested_fields: [weapon]
```
