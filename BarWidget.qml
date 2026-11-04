import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.Commons
import qs.Ui

// OmaOpacity — rodinha do mouse sobre o ícone ajusta a opacidade global das
// janelas (decoration:active_opacity / inactive_opacity do Hyprland).
// Esses valores multiplicam as regras de janela, então a janela sem foco
// continua um pouco mais transparente que a ativa.
//
//   rodinha ↑/↓   +/- step%
//   clique esq.   volta para 100%
//   clique dir.   alterna entre 100% e o último valor usado
//
// IPC: omarchy-shell omaopacity up|down|reset|toggle|set <0-100>|get
BarWidget {
  id: root
  moduleName: "omaopacity"

  readonly property int step: Number(setting("step", 5)) || 5
  readonly property int minPercent: Math.max(5, Number(setting("min", 20)) || 20)
  readonly property int maxPercent: 100
  readonly property bool showOsd: setting("osd", true) !== false

  property int percent: 100
  property int lastNonFull: 85
  property real wheelAccumulator: 0
  property bool loaded: false

  readonly property string statePath: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state")) + "/omaopacity"

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  function clamp(v) {
    return Math.max(minPercent, Math.min(maxPercent, Math.round(v)))
  }

  function apply() {
    var f = (percent / 100).toFixed(2)
    Quickshell.execDetached([
      "hyprctl", "eval",
      "hl.config({ decoration = { active_opacity = " + f + ", inactive_opacity = " + f + " } })"
    ])
    if (!Hyprland.usingLua) {
      Quickshell.execDetached(["hyprctl", "keyword", "decoration:active_opacity", f])
      Quickshell.execDetached(["hyprctl", "keyword", "decoration:inactive_opacity", f])
    }
  }

  function setPercent(v, osd) {
    var next = clamp(v)
    if (next < 100) lastNonFull = next
    percent = next
    apply()
    save()
    if (osd && showOsd)
      Quickshell.execDetached(["omarchy-shell", "osd", "show",
        JSON.stringify({ icon: "󰖌", message: "Opacidade", value: percent, max: 100, progressText: percent + "%" })])
  }

  function save() {
    if (!loaded) return
    stateFile.setText(JSON.stringify({ percent: percent, lastNonFull: lastNonFull }) + "\n")
  }

  function toggle() {
    setPercent(percent < 100 ? 100 : lastNonFull, true)
  }

  FileView {
    id: stateFile
    path: root.statePath
    printErrors: false
    // Uma instância do widget por monitor: todas observam o mesmo arquivo
    // e ficam em sincronia quando qualquer uma muda o valor.
    watchChanges: true
    onFileChanged: reload()
    onLoaded: {
      try {
        var s = JSON.parse(text())
        if (s.lastNonFull) root.lastNonFull = root.clamp(s.lastNonFull)
        if (s.percent) root.percent = root.clamp(s.percent)
      } catch (e) {}
      if (!root.loaded) {
        root.loaded = true
        root.apply()
      }
    }
    onLoadFailed: {
      root.loaded = true
      root.apply()
    }
  }

  // `hyprctl reload` reseta a decoration; reaplica o valor salvo.
  Connections {
    target: Hyprland
    function onRawEvent(event) {
      if (event && event.name === "configreloaded") Qt.callLater(root.apply)
    }
  }

  IpcHandler {
    target: "omaopacity"
    function up(): string { root.setPercent(root.percent + root.step, true); return String(root.percent) }
    function down(): string { root.setPercent(root.percent - root.step, true); return String(root.percent) }
    function reset(): string { root.setPercent(100, true); return "100" }
    function toggle(): string { root.toggle(); return String(root.percent) }
    function set(value: string): string { root.setPercent(Number(value), true); return String(root.percent) }
    function get(): string { return String(root.percent) }
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.percent >= 100 ? "󰖌" : "󰖎"
    active: root.percent < 100
    tooltipText: "Opacidade: " + root.percent + "%  (rodinha ajusta · clique = 100% · direito alterna)"
    onPressed: function(b) {
      if (b === Qt.RightButton) root.toggle()
      else root.setPercent(100, true)
    }
    onWheelMoved: function(delta) {
      var wheel = Util.wheelSteps(root.wheelAccumulator, delta)
      root.wheelAccumulator = wheel.remainder
      if (wheel.steps !== 0) root.setPercent(root.percent + wheel.steps * root.step, true)
    }
  }
}
