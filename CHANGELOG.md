# Changelog

## 1.2.2 — 2026-12-05

- Enforce a shared byte limit on both hyprctl output streams while reading,
  before decoding or parsing the reply. The limit includes focused-window metadata.

## 1.2.1 — 2026-12-04

- Bound Hyprland's Lua opacity-rule registry across repeated edits, removals,
  and reapplication, without adding effects to existing rules.
- After a live upgrade from 1.2.0, the next normal Hyprland configuration
  reload clears old disabled registrations. The plugin does not force a reload.

## 1.2.0 — 2026-12-01

- Share one throttled controller across monitors and preserve the final slider
  value; bound process and file-lock waits and check every compositor reply.
- Select Lua or Hyprlang before writing; no speculative Lua call on legacy.
- Move compositor operations into a Python standard-library helper with atomic
  private persistence, legacy state migration and partial-failure rollback.
- Capture exact compositor baselines and expose acknowledged explicit restore;
  pause reapplication after restore. First use follows the current theme.
- Follow the shell language live (English/Brazilian Portuguese), localize numbers
  and keep user-provided names and errors in plain-text UI sinks.
- Add named pair profiles, manual Focus preset, optional bar percentage and
  expandable native settings for step, minimum, OSD, blur and application rules.
- Add exact-class absolute Lua rules with owned handles and individual removal;
  keep legacy app rules unavailable rather than deleting unrelated rules.
- Keep plugin ID, existing IPC commands and inline settings compatible. Add
  `status`, `restore`, profile, blur and app IPC commands.
- Add Python regression tests, QML syntax/runtime smoke checks and GitHub Actions.
- Document Python 3.10+, real validation evidence, asynchronous IPC semantics,
  safe removal, compatibility limits and official marketplace verification.

## 1.1.0 — 2026-11-04

- New volume-style tray (left click on the icon), built with Omarchy's own
  panel components: on/off switch, separate sliders for the focused and
  unfocused windows, presets row and full keyboard navigation.
- Scroll now moves both values while keeping their difference.
- Left click opens the tray (was: reset to 100%).
- New settings: `presets`. New IPC: `active`, `inactive`, `open`, `close`, `panel`;
  `get` now prints `<active> <inactive>`.
- State file migrates automatically from the 1.0 format.
- Entry point renamed from `BarWidget.qml` to `Panel.qml`.

## 1.0.0 — 2026-11-04

- First public release.
- Scroll over the bar icon to change global window opacity in configurable steps.
- Left click resets to 100%; right click toggles between 100% and the last value.
- On-screen display (OSD) feedback, persistent state, multi-monitor sync.
- Re-applies the saved value after `hyprctl reload`.
- IPC: `omarchy-shell omaopacity up|down|reset|toggle|set <n>|get`.
