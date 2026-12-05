# OmaOpacity

> 🇧🇷 [Leia em português](README.pt-BR.md)

A small [Omarchy](https://omarchy.org) bar widget for Hyprland window opacity.
Scroll the icon, open the volume-style tray, or use IPC. The main tray keeps
its two sliders and presets; **Profiles & settings** opens the optional controls.

![OmaOpacity tray (1.1 interface)](preview.png)

## Version 1.2.2

- Bounds combined Hyprland command output to 128 KiB during reading, before text decoding or JSON parsing. This also covers focused-window metadata.

### Changes introduced in 1.2.1

- Repeated changes to per-app opacity no longer grow the rule registry without
  bound. A normal Hyprland config reload after upgrading from 1.2.0 clears
  old disabled registrations; the plugin never forces a reload.

### Changes introduced in 1.2.0

- One controller and one IPC target shared by every monitor.
- Slider and scroll changes are coalesced in 80 ms windows, including the final
  value. No concurrent compositor writes or per-monitor duplicate processes.
- Checked `hyprctl` replies, 2.5 s command timeouts, bounded lock waits,
  rollback on partial failure, and visible errors instead of silent success.
- Backend selected before writing: Lua `hl.config` or Hyprlang `keyword`, never both.
- Atomic, private state files; automatic migration from 1.0 and 1.1.
- First installation follows the current theme until you make a change.
- Explicit restoration of the captured compositor settings before removal.
- Live Omarchy translations: English and Brazilian Portuguese, English fallback
  for other languages, localized numbers and the shell's mirrored panel layout.
- Up to 12 named opacity profiles, a **Focus · 100% / 65%** shortcut, graphical
  scroll/minimum/OSD/percentage preferences, and an optional bar percentage.
- Optional blur toggle. Lua application rules use exact classes and absolute
  opacity, with separate focused/unfocused controls and individually removable rules.

No runtime network access, telemetry, configuration-file editing, privilege
escalation, external Python packages, or downloaded executable code.

## Requirements and compatibility

- Omarchy's Quickshell shell with `qs.Ui` components and
  `qs.Commons.Translations`; Python **3.10+** and `hyprctl` on PATH.
- Tested locally with Omarchy **4.5.0-3**, Hyprland **0.56.2**, and Quickshell
  **0.3.2**. An exact older minimum Omarchy version has not been established;
  shells without these components cannot load this release.
- Lua and Hyprlang global command paths have regression tests. Full desktop
  integration was checked only on the versions recorded in [VALIDATION.md](VALIDATION.md).
- Application rules require Lua's `hl.window_rule` handles and `set_enabled`.
  Hyprlang application rules are deliberately unavailable: removing anonymous
  legacy rules could disturb rules belonging to the user's theme or other tools.
- Blur is enabled only when the compositor exposes a readable
  `decoration.blur.enabled` / `decoration:blur:enabled` option. The toggle changes
  enablement only; radius and passes remain controlled by the user's theme.

## Install or update

```sh
omarchy plugin add https://github.com/Rodrigogbhs/omaopacity.git --enable
# Existing installation:
omarchy plugin update io.github.rodrigogbhs.omaopacity
```

Installation follows the repository's default branch. The official marketplace
may still serve an older verified snapshot while a newer commit awaits review;
see [SUBMISSION.md](SUBMISSION.md). No marketplace publication is implied by a tag.

## Controls

| Action | Result |
| --- | --- |
| Left click | Open / close the tray |
| Scroll icon | Adjust both global values, preserving their difference at both limits |
| Right click icon / transparency switch | Toggle 100% ↔ last transparent pair |
| Drag / scroll slider | Adjust that global value |
| Right click slider | Set that value to 100% |
| Preset | Set both global values |
| `j/k`, arrows, `Enter` | Navigate and activate the main tray |
| `Tab` in main tray | Switch to another bar panel |
| Profiles & settings | Expand optional controls; `Tab` navigates them, `Esc` returns |

Profiles store the focused/unfocused global pair. Save the current pair with a
name, then click its button to recall it. Right click or press Delete on a
profile button to delete it. **Focus** is a manual preset, not an automatic mode.

Application rules live in the expanded section. Enter an **exact window class**
(as reported by `hyprctl -j clients`), set the application sliders, then save.
These sliders do not change global opacity. Rules apply to existing and new
windows of that class. Click **Remove <class>** to remove a rule.

Global opacity normally multiplies with theme/window rules. OmaOpacity's own
application rules use `override` for focused/unfocused opacity to avoid that
extra multiplication; client-provided transparency, fullscreen opacity and
conflicting later rules can still affect the result. Rules are scoped to a
class, not one particular window. The plugin never deletes other tools' rules.
Disabled Lua rule handles remain in the compositor until its next config reload.

## Settings

Existing inline settings in `~/.config/omarchy/shell.json` remain supported:

```json
{
  "id": "io.github.rodrigogbhs.omaopacity",
  "step": 5,
  "min": 20,
  "osd": true,
  "indicator": false,
  "presets": [100, 90, 80, 70, 60],
  "backend": "auto"
}
```

| Key | Default | Meaning |
| --- | --- | --- |
| `step` | `5` | Scroll / IPC step; 1–100 |
| `min` | `20` | Minimum opacity; hard floor 5, maximum 100 |
| `osd` | `true` | Show the native OSD after a successful change, when the tray is closed |
| `indicator` | `false` | Add the focused percentage to the bar icon |
| `presets` | `[100,90,80,70,60]` | Up to six finite percentage values |
| `backend` | `auto` | Use Quickshell's `Hyprland.usingLua`; explicit `lua` / `hyprlang` is available |

Preferences changed in the graphical controls are stored in the state file and
**take precedence** over the corresponding inline defaults. Profiles contain
opacity pairs only. There is no timer, workspace automation, automatic app
profile switching or background polling.

## IPC

The existing commands remain available:

```sh
omarchy-shell omaopacity up
omarchy-shell omaopacity down
omarchy-shell omaopacity reset             # 100/100, not baseline restoration
omarchy-shell omaopacity toggle
omarchy-shell omaopacity set 80
omarchy-shell omaopacity active 85
omarchy-shell omaopacity inactive 70
omarchy-shell omaopacity get               # "<active> <inactive>"
omarchy-shell omaopacity panel             # also: open, close
```

New commands:

```sh
omarchy-shell omaopacity status            # readiness, pending work, error, state, capabilities
omarchy-shell omaopacity saveProfile Work
omarchy-shell omaopacity profile Work
omarchy-shell omaopacity deleteProfile Work
omarchy-shell omaopacity blur on           # on / off
omarchy-shell omaopacity app Alacritty 90 75
omarchy-shell omaopacity removeApp Alacritty
omarchy-shell omaopacity restore
```

Changes are asynchronous: numeric replies describe the requested value, not a
synchronous compositor acknowledgment. After a queued operation, check `status`
for `busy: false`, no pending work, and an empty `error`. The tray also displays
failures. Invalid/nonfinite numbers are rejected; valid values are clamped.

## Restore and remove safely

**Restore before disabling or removing the plugin.** `reset` means 100/100;
`restore` means the exact original compositor values captured before the first
change in the current compositor session, plus removal of the plugin's own rules.
A theme/config reload refreshes the baseline before managed values are reapplied.
The baseline belongs to a compositor session and is not reused after reboot.

1. Select **Restore previous compositor settings**, or run
   `omarchy-shell omaopacity restore`.
2. Wait until `status` reports idle, `state.paused: true` and an empty `error`.
3. Disable or remove:

```sh
omarchy plugin remove io.github.rodrigogbhs.omaopacity
```

Restoration pauses automatic reapplication until the next opacity/blur/app
change. Omarchy has no reliable asynchronous plugin-removal hook: closing or
killing the shell cannot guarantee restoration. There is deliberately no
unacknowledged destructor command and no unconditional `hyprctl reload`.

If the shell is unavailable but the plugin files still exist, run its local
helper directly, then check `ok: true` in the JSON response:

```sh
python3 ~/.config/omarchy/plugins/io.github.rodrigogbhs.omaopacity/backend/omaopacity.py \
  '{"action":"restore","backend":"auto"}'
```

On old Hyprland without `status.configProvider`, pass `"backend":"hyprlang"`
explicitly. If the baseline is missing or corrupt, the plugin cannot reconstruct
prior runtime changes. Repair/back up the state file manually; it will not
silently overwrite corrupt state or reset the entire compositor for you.

## State and architecture

State stays at `$XDG_STATE_HOME/omaopacity` (default
`~/.local/state/omaopacity`). A separate `.lock` serializes helper transactions;
files use mode 0600 and writes use an atomic replacement and fsync. Saved
profiles, preferences, application rules and the restoration snapshot share the
versioned JSON state. Existing `{percent,lastNonFull}` and
`{active,inactive,lastActive,lastInactive}` formats migrate automatically.

- `Panel.qml`: compact bar icon, native tray and main keyboard navigation.
- `Settings.qml`: optional controls built from the same Omarchy components.
- `core/Controller.qml`: shared state, 80 ms coalescing, ordered queue, IPC, OSD.
- `backend/omaopacity.py`: standard-library-only transactions, locking, validation,
  checked compositor commands, migration and recovery.
- `i18n/`: live shell-language catalogs.
- `tests/`, `.github/workflows/ci.yml`: regression and package checks.

## Validation and troubleshooting

```sh
python3 -m unittest discover -s tests -v
python3 tests/check_qml.py                  # requires Qt 6 qmlformat
python3 tests/qml_smoke.py                  # requires installed Omarchy + Quickshell
python3 tests/qml_smoke.py --panel          # opens an isolated tray with a fake helper
omarchy plugin validate .
```

GitHub Actions runs Python 3.10/3.13 regression checks and Qt QML syntax checks.
The QML runtime tests require a real Omarchy installation and run locally.
See [VALIDATION.md](VALIDATION.md) for exact evidence and limitations.

For failures, inspect `omarchy-shell omaopacity status`. Ensure Python3 and
`hyprctl` exist and only one plugin ID is installed; an old copy named
`omaopacity` can conflict with the shared IPC target/state file. A write failure
keeps the previous saved state and attempts to roll back the compositor. If the
compositor also rejects rollback, a persisted recovery journal blocks further
adjustments until a successful restore; inspect the error before continuing. Desktop state changed by other
opacity tools may conflict with this plugin's saved intent.

## License

[MIT](LICENSE) © Rodrigo Guimaraes
