# Official marketplace update

- Plugin ID (unchanged): `io.github.rodrigogbhs.omaopacity`
- Version: `1.2.0`
- Repository: https://github.com/Rodrigogbhs/omaopacity
- Kind: `bar-widget`; root manifest: `manifest.json`; entry: `Panel.qml`
- Existing marketplace category: `Appearance`
- Existing marketplace tags: `bar`, `hyprland`, `quickshell`
- License: MIT; author: Rodrigo Guimaraes

## Existing listing and update procedure

OmaOpacity 1.1.0 was published from snapshot
`02d06d0c5fafc4d9220e0aba674ede1479daf6c2`:
[original submission](https://github.com/omacom/omarchy-plugin-marketplace/issues/13886).

This is an update of that listing, not a new plugin submission. Follow the
[official publishing guide](https://plugins.omarchy.org/publish.html) and the
[verification update procedure](https://github.com/omacom/omarchy-plugin-marketplace/blob/main/VERIFICATION.md#promoting-a-plugin-update).
Use the [verification issue form](https://github.com/omacom/omarchy-plugin-marketplace/issues/new?template=verify-plugin.yml)
with **Verify and publish a newer upstream commit**, the unchanged plugin ID,
repository root URL, and the full 40-character SHA of current `main` after CI
and merge. Do not submit a feature-branch commit as the default-branch snapshot.

The existing marketplace snapshot remains authoritative until the exact update
commit passes the official workflow and a write-authorized marketplace
maintainer approves it with `approved-and-verified`; publication/deployment
must then complete. An issue, upstream release, passing local tests or an
approval label by itself is not proof of marketplace publication. The
marketplace's reports determine whether additional fixes/review are necessary.

## Runtime behavior and dependencies

Python 3.10+ (standard library only), Quickshell/Omarchy `qs.Ui` and
`qs.Commons.Translations`, and `hyprctl` must be installed locally. There is no
custom installer or build step. Installation uses the standard `omarchy plugin
add` / `update` workflow and the root manifest validates with `omarchy plugin
validate .`.

- Runtime network, telemetry, credentials, remote executable downloads,
  privilege escalation and writes to Hyprland/shell config files: **none**.
- Local process execution: checked `hyprctl` calls for runtime opacity, optional
  blur and owned Lua application rules; native `omarchy-shell osd show` feedback.
- Local storage: `$XDG_STATE_HOME/omaopacity` plus `.lock`, mode 0600, atomic
  replacement, fsync and bounded flock. Legacy state formats migrate.
- Lua named application rules are disabled through their own retained handles;
  no other application's rules are deleted. Legacy app rules are unavailable.
- Restore is explicit and acknowledged. There is no reliable asynchronous
  Omarchy removal hook; the user must restore and wait for idle/paused status
  before removal. This limitation and standalone recovery are documented in
  both READMEs. No unconditional compositor reload is used as a substitute.
- UI uses native components and plain-text sinks for user profile names,
  application classes and diagnostics. No remote images are interpreted from
  user-provided text.

See [VALIDATION.md](VALIDATION.md) for checks performed and remaining limitations.
