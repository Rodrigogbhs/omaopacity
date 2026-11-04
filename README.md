# OmaOpacity

> 🇧🇷 [Leia em português](README.pt-BR.md)

A bar widget for [Omarchy](https://omarchy.org) that controls the **global
window opacity** of Hyprland. Hover the icon in the bar and scroll: every
window gets more (or less) transparent, instantly, with an on-screen display
showing the current value.

| Icon | State |
|------|-------|
| `󰖌` | 100% — fully opaque (icon idle) |
| `󰖎` | below 100% — transparency active (icon highlighted) |

## Features

- **Scroll** over the icon to change opacity in configurable steps (default 5%).
- **Left click** resets to 100%.
- **Right click** toggles between 100% and the last value you used.
- **OSD** feedback using Omarchy's own on-screen display.
- **Persistent** — the value survives shell restarts, reboots and `hyprctl reload`.
- **Multi-monitor aware** — every bar instance stays in sync.
- **IPC** — drive it from keybindings or scripts.
- No config files are touched; it only changes runtime Hyprland options.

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

| Action | Result |
|--------|--------|
| Scroll up / down over the icon | + / − one step |
| Left click | Back to 100% |
| Right click | Toggle 100% ↔ last used value |

## Settings

Settings go inline in the widget's entry in `~/.config/omarchy/shell.json`
(hot-reloaded on save):

```json
{
  "id": "io.github.rodrigogbhs.omaopacity",
  "step": 5,
  "min": 20,
  "osd": true
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `step` | `5` | Percent changed per scroll notch / IPC `up`/`down`. |
| `min` | `20` | Lowest allowed opacity in percent (hard floor: 5). |
| `osd` | `true` | Show the on-screen display when the value changes. |

## IPC / keybindings

```sh
omarchy-shell omaopacity up        # + step
omarchy-shell omaopacity down      # − step
omarchy-shell omaopacity reset     # 100%
omarchy-shell omaopacity toggle    # 100% ↔ last value
omarchy-shell omaopacity set 80    # exact value (0-100, clamped to min)
omarchy-shell omaopacity get       # print current value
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

The chosen value is saved as JSON in `$XDG_STATE_HOME/omaopacity`
(usually `~/.local/state/omaopacity`). All bar instances watch that file, and
the widget re-applies the value whenever Hyprland emits `configreloaded`.

## Files

```
manifest.json    Omarchy plugin manifest (bar-widget)
BarWidget.qml    The widget: UI, IPC handler, state persistence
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
