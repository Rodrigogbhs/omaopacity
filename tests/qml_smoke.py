#!/usr/bin/env python3
"""Run the real QML controller offscreen with isolated files and fake helpers.

Requires Quickshell and an installed Omarchy shell. Does not open a panel,
connect to the user's compositor, edit user settings, or call real hyprctl.
The desktop UI still needs a manual Wayland smoke check before a stable release.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MOCK_HELPER = r'''import json, os, pathlib, sys, time
p = pathlib.Path(os.environ["XDG_STATE_HOME"])
request = json.loads(sys.argv[1])
with (p / "requests.jsonl").open("a") as stream:
    stream.write(json.dumps(request) + "\n")
path = p / "mock-state.json"
state = json.loads(path.read_text()) if path.exists() else {
    "active":100,"inactive":100,"lastActive":90,"lastInactive":85,
    "preferences":{},"profiles":{},"apps":{},"paused":False}
if request["action"] == "apply":
    time.sleep(0.04)
    state.update({"active":request["active"],"inactive":request["inactive"]})
elif request["action"] == "restore":
    state.update({"active":95,"inactive":88,"paused":True})
path.write_text(json.dumps(state))
print(json.dumps({"ok":True,"state":state,"capabilities":{"global":True,"blur":True,"apps":False},"error":None}))
'''

HARNESS = '''import QtQuick
import Quickshell
import "plugin/core" as Core
import "plugin/hyprland-mock" as MockHyprland
ShellRoot {
  property QtObject firstClient: QtObject { property bool opened: false }
  property QtObject secondClient: QtObject { property bool opened: false }
  property int stage: 0
  property int ticks: 0
  function fail(message) { console.error("OMAOPACITY_SMOKE_FAIL: " + message); Qt.quit() }
  Component.onCompleted: {
    Core.Controller.attach(firstClient, {backend: "hyprlang"})
    Core.Controller.attach(secondClient, {backend: "hyprlang"})
  }
  Timer {
    interval: 50; running: true; repeat: true
    onTriggered: {
      if (++ticks > 100) { fail("controller did not become idle"); return }
      if (!Core.Controller.loaded || Core.Controller.busy || Core.Controller.pendingPair || Core.Controller.queue.length) return
      if (Core.Controller.error) { fail(Core.Controller.error); return }
      if (stage === 0) {
        if (Core.Controller.clients.length !== 2) { fail("monitor clients are not shared"); return }
        for (var i = 0; i < 20; i++) Core.Controller.setPair(100 - i, 90 - i, false)
        stage = 1
      } else if (stage === 1) {
        if (Core.Controller.activePercent !== 81 || Core.Controller.inactivePercent !== 71) { fail("trailing slider values were lost"); return }
        if (Core.Controller.setPair(NaN, 80, false)) { fail("NaN was accepted"); return }
        Core.Controller.shift(50, false)
        stage = 2
      } else if (stage === 2) {
        if (Core.Controller.activePercent !== 100 || Core.Controller.inactivePercent !== 90) { fail("gap lost at upper boundary"); return }
        Core.Controller.shift(-200, false)
        stage = 3
      } else if (stage === 3) {
        if (Core.Controller.activePercent !== 30 || Core.Controller.inactivePercent !== 20) { fail("gap lost at lower boundary"); return }
        Core.Controller.setPair(60, 50, false)
        Core.Controller.request({action: "restore"})
        stage = 4
      } else if (stage === 4) {
        if (!Core.Controller.state.paused || Core.Controller.activePercent !== 95 || Core.Controller.inactivePercent !== 88) { fail("restore response was not acknowledged"); return }
        // An edit during the reload debounce must resume even while restore
        // has paused automatic reapplication. The native signal source is
        // mocked; the controller's production event handler is unchanged.
        MockHyprland.Hyprland.rawEvent({name: "configreloaded"})
        Core.Controller.setPair(75, 65, false)
        stage = 5
      } else {
        if (Core.Controller.activePercent !== 75 || Core.Controller.inactivePercent !== 65) { fail("edit during paused reload was lost"); return }
        console.log("OMAOPACITY_SMOKE_OK")
        Qt.quit()
      }
    }
  }
}
'''

PANEL_HARNESS = '''import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import qs.Ui as Ui
import "plugin" as Plugin
ShellRoot {
  property int ticks: 0
  property string screenshotPath: __SCREENSHOT_PATH__
  property string markup: '<img src="https://example.invalid/tracker">'
  function checkText(item) {
    var count = 0
    if (item.textFormat !== undefined && item.text !== undefined && String(item.text).indexOf(markup) >= 0) {
      if (item.textFormat !== Text.PlainText) throw new Error("Markup reached rich-text rendering")
      count++
    }
    for (var i = 0; item.children && i < item.children.length; i++) count += checkText(item.children[i])
    return count
  }
  Commons.Translations { id: translations; directory: Qt.resolvedUrl("plugin/i18n") }
  property QtObject fakeBar: Ui.PluginBarApi {
    pluginId: "omaopacity-smoke"; moduleName: "omaopacity-smoke"
    foreground: "#eeeeee"; barForeground: "#eeeeee"; background: "#202020"
    fontFamily: "monospace"; barSize: 40
  }
  PanelWindow {
    id: barWindow
    screen: Quickshell.screens[0]
    anchors { top: true; left: true; right: true }
    implicitHeight: 40
    exclusionMode: ExclusionMode.Ignore
    color: "#202020"
    Plugin.Panel { id: widget; bar: fakeBar; x: 200; anchors.verticalCenter: parent.verticalCenter }
    Plugin.Panel { id: secondWidget; bar: fakeBar; x: 250; anchors.verticalCenter: parent.verticalCenter }
    Plugin.Settings { id: markupProbe; visible: false; width: 340; manager: widget.manager; strings: translations; bar: fakeBar }
  }
  Process {
    id: capture
    command: ["grim", "-s", "1", "-g", (barWindow.screen.x + Math.round(Math.max(Commons.Style.gapsOut, widget.x + widget.width / 2 - Commons.Style.space(340) / 2))) + "," + (barWindow.screen.y + 40 + Commons.Style.gapsOut) + " " + Commons.Style.space(340) + "x" + Math.min(Commons.Style.space(650), barWindow.screen.height - 40 - Commons.Style.gapsOut * 2), screenshotPath]
    stdout: StdioCollector {}
    stderr: StdioCollector {}
    onExited: function(code) {
      if (code === 0) console.log("OMAOPACITY_SMOKE_OK")
      else console.error("OMAOPACITY_SMOKE_FAIL: screenshot capture failed")
      Qt.quit()
    }
  }
  Timer {
    interval: 150; running: true; repeat: true
    onTriggered: {
      if (++ticks > 30) { console.error("OMAOPACITY_SMOKE_FAIL: panel did not load"); Qt.quit(); return }
      if (!widget.manager.loaded || widget.manager.busy) return
      if (widget.manager.error) { console.error("OMAOPACITY_SMOKE_FAIL: " + widget.manager.error); Qt.quit(); return }
      if (ticks === 2) {
        var state = Object.assign({}, widget.manager.state)
        state.profiles = {}; state.profiles[markup] = {active: 80, inactive: 70}
        state.apps = {}; state.apps[markup] = {active: 80, inactive: 70}
        widget.manager.state = state
        widget.open()
      }
      if (ticks === 5) widget.showSettings()
      if (ticks >= 10) {
        if (!widget.opened || !widget.details || widget.manager.clients.length !== 2) {
          console.error("OMAOPACITY_SMOKE_FAIL: panel/settings/multi-monitor state")
        } else {
          try {
            if (checkText(markupProbe) < 2) throw new Error("Markup regression fixtures were not rendered")
          } catch (error) { console.error("OMAOPACITY_SMOKE_FAIL: " + error); Qt.quit(); return }
          if (screenshotPath) { stop(); capture.running = true; return }
          console.log("OMAOPACITY_SMOKE_OK")
        }
        Qt.quit()
      }
    }
  }
}
'''


def main():
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--panel", action="store_true", help="Also open the real tray and settings briefly in the existing Wayland session (fake helper only).")
    arguments.add_argument("--screenshot", type=Path, help="With --panel, capture only the tray area to this PNG path.")
    options = arguments.parse_args()
    quickshell = shutil.which("quickshell")
    omarchy = Path(os.environ.get("OMARCHY_PATH", "/usr/share/omarchy"))
    if not quickshell or not (omarchy / "shell/Commons/qmldir").is_file():
        print("SKIP: the QML runtime smoke check requires Quickshell and Omarchy.")
        return 2
    if options.panel and not os.environ.get("WAYLAND_DISPLAY"):
        print("SKIP: --panel requires an existing Wayland session.")
        return 2
    if options.screenshot and not options.panel:
        arguments.error("--screenshot requires --panel")
    with tempfile.TemporaryDirectory(prefix="omaopacity-qml-") as directory:
        temporary = Path(directory)
        for name in ("home", "config", "state", "cache", "runtime", "bin", "plugin/backend"):
            (temporary / name).mkdir(parents=True, exist_ok=True)
        (temporary / "runtime").chmod(0o700)
        # Only the controller is loaded; KeyboardPanel requires a real Wayland
        # PanelWindow backend and cannot be verified by an offscreen process.
        shutil.copytree(ROOT / "core", temporary / "plugin/core")
        shutil.copytree(ROOT / "i18n", temporary / "plugin/i18n")
        (temporary / "Commons").symlink_to(omarchy / "shell/Commons", target_is_directory=True)
        if options.panel:
            (temporary / "Ui").symlink_to(omarchy / "shell/Ui", target_is_directory=True)
            for source in ROOT.glob("*.qml"):
                shutil.copy2(source, temporary / "plugin" / source.name)
        else:
            mock_directory = temporary / "plugin/hyprland-mock"
            mock_directory.mkdir()
            (mock_directory / "qmldir").write_text("singleton Hyprland 1.0 Hyprland.qml\n")
            (mock_directory / "Hyprland.qml").write_text(
                "pragma Singleton\nimport QtQuick\nQtObject { property bool usingLua: false; property var focusedMonitor: null; signal rawEvent(var event) }\n"
            )
            controller_path = temporary / "plugin/core/Controller.qml"
            controller_path.write_text(controller_path.read_text().replace(
                "import Quickshell.Hyprland", 'import "../hyprland-mock"', 1,
            ))
        (temporary / "plugin/backend/omaopacity.py").write_text(MOCK_HELPER)
        panel_harness = PANEL_HARNESS.replace("__SCREENSHOT_PATH__", json.dumps(str(options.screenshot.resolve()) if options.screenshot else ""))
        (temporary / "shell.qml").write_text(panel_harness if options.panel else HARNESS)
        for name, body in {
            "hyprctl": '#!/bin/sh\nprintf \'{"float":1,"int":0,"bool":true}\\n\'\n',
            "omarchy-shell": "#!/bin/sh\nexit 0\n",
        }.items():
            path = temporary / "bin" / name
            path.write_text(body)
            path.chmod(0o700)
        environment = os.environ.copy()
        for name in ("HYPRLAND_INSTANCE_SIGNATURE", "WAYLAND_DISPLAY", "DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
            environment.pop(name, None)
        environment.update({
            "QT_QPA_PLATFORM": "wayland" if options.panel else "offscreen", "QT_QPA_PLATFORMTHEME": "basic",
            "QT_QUICK_BACKEND": "software", "HOME": str(temporary / "home"),
            "XDG_CONFIG_HOME": str(temporary / "config"),
            "XDG_STATE_HOME": str(temporary / "state"),
            "XDG_CACHE_HOME": str(temporary / "cache"),
            "XDG_RUNTIME_DIR": str(temporary / "runtime"),
            "OMARCHY_PATH": str(omarchy),
            "PATH": str(temporary / "bin") + os.pathsep + environment["PATH"],
        })
        if options.panel:
            # Use an absolute display socket because XDG_RUNTIME_DIR is isolated.
            display = Path(os.environ["WAYLAND_DISPLAY"])
            environment["WAYLAND_DISPLAY"] = str(display if display.is_absolute() else Path(os.environ["XDG_RUNTIME_DIR"]) / display)
        try:
            result = subprocess.run(
                [quickshell, "--path", str(temporary / "shell.qml"), "--no-color"],
                env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=15,
            )
        except subprocess.TimeoutExpired as exc:
            print("QML smoke timed out:", exc.stdout)
            return 1
        if result.returncode or "OMAOPACITY_SMOKE_OK" not in result.stdout or "OMAOPACITY_SMOKE_FAIL" in result.stdout:
            print(result.stdout)
            return 1
        if options.panel:
            if "TypeError:" in result.stdout or "ReferenceError:" in result.stdout or "Failed to load" in result.stdout:
                print(result.stdout)
                return 1
            print("QML panel runtime passed: real Omarchy tray, settings, and two shared bar clients (fake backend)")
            return 0
        requests = [json.loads(line) for line in (temporary / "state/requests.jsonl").read_text().splitlines()]
        actions = [request["action"] for request in requests]
        expected = ["start", "apply", "apply", "apply", "restore", "apply"]
        if actions != expected:
            print("Unexpected helper requests:", actions, "expected", expected)
            return 1
        if requests[1]["active"] != 81 or requests[1]["inactive"] != 71:
            print("Burst did not coalesce to the final value:", requests[1])
            return 1
        print("QML runtime passed: shared controller, burst coalescing, bounded gap, invalid input, restore ordering, edit during paused reload")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
