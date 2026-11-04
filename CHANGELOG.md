# Changelog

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
