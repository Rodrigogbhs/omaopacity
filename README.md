# OmaOpacity

> 🇧🇷 [Leia em português](README.pt-BR.md)

A bar widget for [Omarchy](https://omarchy.org) that controls the **global
window opacity** of Hyprland, with a tray that looks and behaves like
Omarchy's own volume panel. Scroll over the icon for quick changes, or click
it to open the tray and fine-tune the focused and unfocused windows
separately.

![OmaOpacity tray](preview.png)

| Icon | State |
|------|-------|
| `󰖌` | 100% — fully opaque (icon idle) |
| `󰖎` | below 100% — transparency active (icon highlighted) |
| `󰖐` | focused window at 50% or less |

## Features

- **Volume-style tray** (left click) with:
  - an on/off switch for transparency,
  - a **Focused window** slider (`decoration:active_opacity`),
  - an **Unfocused windows** slider (`decoration:inactive_opacity`),
  - one-click **presets** (100 / 90 / 80 / 70 / 60 % by default),
  - full keyboard navigation, like the other Omarchy panels.
- **Scroll** over the bar icon to change both values in steps (default 5%),
  keeping the gap between focused and unfocused windows.
- **Right click** toggles between 100% and the last values you used.
- **OSD** feedback using Omarchy's own on-screen display (when the tray is closed).
- **Persistent** — survives shell restarts, reboots and `hyprctl reload`.
- **Multi-monitor aware** — every bar instance stays in sync.
- **IPC** — drive it from keybindings or scripts.
- No config files are touched; it only changes runtime Hyprland options.

## Screenshots

| Opaque | Transparent | OSD (scroll on the icon) |
|:------:|:-----------:|:------------------------:|
| ![Tray at 100%](screenshots/tray-opaque.png) | ![Tray at 85% / 70%](screenshots/tray-transparent.png) | ![OSD](screenshots/osd.png) |

## Requirements

- Omarchy with the Quickshell-based Omarchy Shell (`omarchy plugin` command available)
- Hyprland (Lua config on Omarchy Quattro, or legacy `hyprlang` — both supported)
- A Nerd Font (shipped with Omarchy) for the icons

## Install

```sh
omarchy plugin add https://github.com/Rodrigogbhs/omaopacity.git --enable
```

You will be asked which bar section to place it in (default: `right`).

Manual install:

```sh
git clone https://github.com/Rodrigogbhs/omaopacity.git \
  ~/.config/omarchy/plugins/io.github.rodrigogbhs.omaopacity
omarchy plugin enable io.github.rodrigogbhs.omaopacity
```

## Usage

### Bar icon

| Action | Result |
|--------|--------|
| Left click | Open / close the tray |
| Scroll up / down | + / − one step (both sliders, keeping their difference) |
| Right click | Toggle 100% ↔ last used values |

### Tray

```
┌──────────────────────────────────────┐
│ 󰖎  Opacity                   [■■ ]   │  ← switch: transparency on/off
│    FOCUSED 80% · UNFOCUSED 65%       │
├──────────────────────────────────────┤
│ FOCUSED WINDOW                  80%  │
│ ━━━━━━━━━━━━━━━━━━━━━●──────────     │
├──────────────────────────────────────┤
│ UNFOCUSED WINDOWS               65%  │
│ ━━━━━━━━━━━━━━━●────────────────     │
├──────────────────────────────────────┤
│ PRESETS                              │
│ [100%] [90%] [80%] [70%] [60%]       │
└──────────────────────────────────────┘
```

(The UI labels are in Portuguese: *Janela ativa*, *Janelas inativas*,
*Predefinições*.)

| Input | Result |
|-------|--------|
| Drag / scroll a slider | Set that value |
| Right click a slider | Reset that slider to 100% |
| Click a preset | Set both sliders to that value |
| `j` `k` / `↑` `↓` | Move between switch, sliders and presets |
| `h` `l` / `←` `→` | Adjust the selected slider (or pick a preset) |
| `Enter` | Toggle transparency / apply the selected preset |
| `Esc` | Close the tray |
| `Tab` | Jump to the next bar panel |

## Settings

Settings go inline in the widget's entry in `~/.config/omarchy/shell.json`
(hot-reloaded on save):

```json
{
  "id": "io.github.rodrigogbhs.omaopacity",
  "step": 5,
  "min": 20,
  "osd": true,
  "presets": [100, 90, 80, 70, 60]
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `step` | `5` | Percent changed per scroll notch / IPC `up`/`down`. |
| `min` | `20` | Lowest allowed opacity in percent (hard floor: 5). |
| `osd` | `true` | Show the on-screen display when the value changes (only while the tray is closed). |
| `presets` | `[100, 90, 80, 70, 60]` | Buttons shown in the tray's presets row. |

## IPC / keybindings

```sh
omarchy-shell omaopacity up           # + step (both)
omarchy-shell omaopacity down         # − step (both)
omarchy-shell omaopacity reset        # 100% / 100%
omarchy-shell omaopacity toggle       # 100% ↔ last values
omarchy-shell omaopacity set 80       # both to an exact value (clamped to min)
omarchy-shell omaopacity active 85    # focused window only
omarchy-shell omaopacity inactive 70  # unfocused windows only
omarchy-shell omaopacity get          # prints "<active> <inactive>"
omarchy-shell omaopacity panel        # open/close the tray
omarchy-shell omaopacity open         # open the tray
omarchy-shell omaopacity close        # close the tray
```

Example keybindings in `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + ALT + EQUAL", "Opacity up", "omarchy-shell omaopacity up")
o.bind("SUPER + ALT + MINUS", "Opacity down", "omarchy-shell omaopacity down")
o.bind("SUPER + ALT + 0", "Opacity toggle", "omarchy-shell omaopacity toggle")
```

## How it works

The widget sets Hyprland's `decoration:active_opacity` and
`decoration:inactive_opacity` at runtime:

- Omarchy Quattro (Lua config): `hyprctl eval 'hl.config({ decoration = { ... } })'`
- Legacy Hyprland: `hyprctl keyword decoration:active_opacity <v>`

These values **multiply** with per-window opacity rules, so an unfocused
window that the theme already makes slightly transparent stays a bit more
transparent than the focused one.

The chosen values are saved as JSON (`{"active", "inactive", "lastActive", "lastInactive"}`) in `$XDG_STATE_HOME/omaopacity`
(usually `~/.local/state/omaopacity`). All bar instances watch that file, and
the widget re-applies the value whenever Hyprland emits `configreloaded`.

## Files

```
manifest.json    Omarchy plugin manifest (bar-widget, entry point Panel.qml)
Panel.qml        Bar icon + tray: UI, keyboard navigation, IPC, persistence
preview.png      Screenshot of the tray
screenshots/     Opaque tray, transparent tray and OSD
SUBMISSION.md    Community plugin submission notes
CHANGELOG.md     Release history
```

## Update / remove

```sh
omarchy plugin update io.github.rodrigogbhs.omaopacity
omarchy plugin remove io.github.rodrigogbhs.omaopacity
```

Removing the plugin does not reset opacity until the next `hyprctl reload`
(or run `omarchy-shell omaopacity reset` before removing).

## Troubleshooting

- **Nothing happens when scrolling** — check the plugin is listed with
  `omarchy plugin list`, then force a reload: `omarchy-shell shell rescanPlugins`.
- **Value resets after reload** — make sure only one copy of the plugin is
  installed (an older local copy with id `omaopacity` will fight over the same
  state file and IPC target).

## License

[MIT](LICENSE) © Rodrigo Guimaraes
