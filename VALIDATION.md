# Validation

## 1.2.2 — 2026-12-05

- 70 local regression tests passed. New checks run subprocesses to verify a
  shared stdout/stderr byte budget, overflow from either stream, timeout with
  and without open pipes, invalid UTF-8 handling, and focused-window metadata
  at and above the limit.
- These checks exercise subprocess pipes without an active desktop session.

## 1.2.1 — 2026-12-04

- 65 local Python regression tests passed, including 230 repeated app edits and
  a Lua lifecycle simulation that checks bounded registrations and effects.
- Hyprland 0.56.2's real `--verify-config` Lua runtime accepted the generated
  production rule updates. The test checked handle reuse, enable/disable state
  after repeated value changes and removal/re-addition, and preservation of an
  unrelated rule. The old backend failed the same check.
- This configuration-only run did not open windows. Live focus transitions and
  rendered opacity have not been independently verified for 1.2.1. The desktop
  integration results below apply to 1.2.0.

## 1.2.0 — 2026-12-01

### Environment

- Omarchy 4.5.0-3; Quickshell 0.3.2; Hyprland 0.56.2.
- Local Python 3.15.2; CI targets Python 3.10 and 3.13.
- Runtime QML checked with the installed Omarchy Commons/Ui and Qt 6.

### Regression checks

`python3 -m unittest discover -s tests -v` covers old-state migration, exact
baseline restoration, first-install theme preservation, owned global/blur/app
fields, session changes, partial failures and rollback, a persisted journal when rollback
also fails, disk errors,
nonfinite/boolean input, corrupt state, symlink/FIFO refusal, private atomic
files, process timeout, bounded lock waits, backend selection, checked batch
replies, profiles, settings, escaping and package/translation contracts.

`python3 tests/check_qml.py` parses every plugin QML file using Qt's formatter.
This checks syntax, not unresolved external types.

`python3 tests/qml_smoke.py` loads the actual singleton controller offscreen
with a fake helper, private HOME/XDG paths and no compositor connection. It
checks one shared startup for two monitor clients, burst coalescing and the
final value, gap preservation at both boundaries, NaN rejection and restore
queue ordering. It also covers a local change during a reload after restoration.

`python3 tests/qml_smoke.py --panel` loads the actual Panel and Settings against
the installed Omarchy UI on Wayland, using a fake helper and isolated user
paths. The native tray and expanded settings open; two widgets share the
controller. Markup-shaped profile/class names remain Text.PlainText. A captured
340×650 tray image was visually inspected for clipping/layout. Long dynamic
buttons are constrained to the panel width and elide their labels.

`omarchy plugin validate .` validates the root distribution contract. Python
source compilation and `git diff --check` are also required before release.

### Real compositor integration

A separate nested Hyprland session used a private XDG runtime/config/state,
a private D-Bus session, no imported user configuration, and an invalid libseat
backend to prevent acquiring the host DRM seat. Every test mutation explicitly
addressed the private compositor signature through a guarded `hyprctl` wrapper.
The host compositor settings were not changed by these backend tests.

Lua integration checks:

- Fresh startup reads theme opacity 93/81 without changing it.
- Apply 80/65 is confirmed by querying both compositor options.
- Blur enablement is confirmed by querying the actual compositor option.
- A real test window receives an exact-class 50/40 rule; focused `opacity=0.5`
  and `opacity_override=true` are confirmed through `getprop`.
- Config reload restores test config 93/81 and blur off; reapply restores
  managed 80/65, blur on and the owned application rule.
- Removing the application rule restores `opacity=1` and override false.
- Restore returns exact 93/81 and blur off, with no configuration errors.

The same startup, global apply, blur, reload/reapply and restore checks passed
in a separate **Hyprlang** config session on Hyprland 0.56.2. Application rules
were rejected as unsupported without changing global values. The legacy blur
option uses an integer 0/1 representation; both bool and int replies are handled.

Both backends also passed a real test-theme change from 93/81 to **96/84**:
reload captured the new theme, reapply restored managed 80/65, and restore
returned **96/84**, rather than the earlier baseline.

### Limits

These checks do not establish a minimum historical Omarchy version, certify
all themes/GPUs, or test genuine physical multi-monitor hotplug. Multi-monitor
sharing is tested with two real widget instances in the same shell engine.
App rules are supported through the Lua API only; fullscreen and conflicting
rules can affect opacity. Blur radius/passes remain the theme's responsibility.
Automatic workspace/app profile selection was not implemented.

A removed/killed shell cannot await restoration. The release provides explicit
restore plus persisted recovery data, and requires restore before removal.
Corrupt/missing baselines cannot reconstruct previous unknown runtime state.
Marketplace approval and deployment are external checks, independent of local
validation and the repository's CI; see SUBMISSION.md.
