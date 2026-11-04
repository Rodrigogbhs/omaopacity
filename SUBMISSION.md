# Community plugin submission

- Plugin ID: `io.github.rodrigogbhs.omaopacity`
- Kind: bar widget
- Category: System
- Tags: `hyprland`, `quickshell`, `opacity`, `transparency`, `bar-widget`
- Runtime network access: none
- Runtime privilege escalation: none
- Runtime data collection: none

The widget changes Hyprland's runtime `decoration:active_opacity` and
`decoration:inactive_opacity` through local `hyprctl` calls (Lua `hl.config`
on Omarchy Quattro, `hyprctl keyword` on legacy Hyprland). It never edits a
Hyprland configuration file. The chosen value is stored in a single small JSON
file at `$XDG_STATE_HOME/omaopacity` so it survives restarts and
`hyprctl reload`.
