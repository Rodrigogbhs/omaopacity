import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// OmaOpacity — controle de opacidade global das janelas no estilo da bandeja
// de volume do Omarchy.
//
// Barra:
//   rodinha ↑/↓    +/- step% (ativa e inativas juntas, mantendo a diferença)
//   clique esq.    abre/fecha a bandeja
//   clique dir.    alterna entre 100% e os últimos valores usados
//
// Bandeja:
//   switch         transparência ligada/desligada (mesmo que o clique direito)
//   ATIVA          slider da janela com foco   (decoration:active_opacity)
//   INATIVAS       slider das demais janelas   (decoration:inactive_opacity)
//   presets        aplica o valor nas duas de uma vez
//   teclado        j/k ou ↑/↓ escolhe a linha · h/l ou ←/→ ajusta
//                  Enter alterna · Esc fecha
//
// IPC: omarchy-shell omaopacity up|down|reset|toggle|set <n>|active <n>|
//      inactive <n>|get|open|close|panel
Panel {
  id: root
  moduleName: "omaopacity"
  manageIpc: false

  readonly property int step: Math.max(1, Number(setting("step", 5)) || 5)
  readonly property int minPercent: Math.max(5, Math.min(100, Number(setting("min", 20)) || 20))
  readonly property int maxPercent: 100
  readonly property bool showOsd: setting("osd", true) !== false
  readonly property var presets: {
    var p = setting("presets", [100, 90, 80, 70, 60])
    return Array.isArray(p) && p.length > 0 ? p : [100, 90, 80, 70, 60]
  }

  property int activePercent: 100
  property int inactivePercent: 100
  property int lastActive: 90
  property int lastInactive: 85
  property real wheelAccumulator: 0
  property bool loaded: false

  readonly property bool transparent: activePercent < 100 || inactivePercent < 100
  readonly property string statePath: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state")) + "/omaopacity"

  // Cursor do teclado na bandeja: "header" (switch), "active", "inactive", "presets".
  property bool cursorActive: false
  property string focusRow: "active"
  property int presetIndex: 0
  readonly property var rows: ["header", "active", "inactive", "presets"]

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  onOpenedChanged: if (!opened) cursorActive = false

  // ---------- lógica ----------

  function clamp(v) {
    return Math.max(minPercent, Math.min(maxPercent, Math.round(Number(v) || 0)))
  }

  function icon() {
    if (!transparent) return "󰖌"
    return activePercent <= 50 ? "󰖐" : "󰖎"
  }

  function describe(a, i) {
    if (a >= 100 && i >= 100) return "Opaco"
    if (a === i) return a + "% · transparente"
    return "Ativa " + a + "% · inativas " + i + "%"
  }

  function apply() {
    var a = (activePercent / 100).toFixed(2)
    var i = (inactivePercent / 100).toFixed(2)
    Quickshell.execDetached([
      "hyprctl", "eval",
      "hl.config({ decoration = { active_opacity = " + a + ", inactive_opacity = " + i + " } })"
    ])
    if (!Hyprland.usingLua) {
      Quickshell.execDetached(["hyprctl", "keyword", "decoration:active_opacity", a])
      Quickshell.execDetached(["hyprctl", "keyword", "decoration:inactive_opacity", i])
    }
  }

  function osd() {
    if (!showOsd || opened) return
    Quickshell.execDetached(["omarchy-shell", "osd", "show",
      JSON.stringify({ icon: icon(), message: "Opacidade", value: activePercent, max: 100, progressText: activePercent + "%" })])
  }

  function setPair(a, i, withOsd) {
    activePercent = clamp(a)
    inactivePercent = clamp(i)
    if (transparent) {
      lastActive = activePercent
      lastInactive = inactivePercent
    }
    apply()
    save()
    if (withOsd) osd()
  }

  // Move as duas juntas preservando a diferença entre ativa e inativas.
  function shift(delta, withOsd) {
    var a = clamp(activePercent + delta)
    var moved = a - activePercent
    setPair(a, inactivePercent + moved, withOsd)
  }

  function setBoth(v, withOsd) { setPair(v, v, withOsd) }

  function toggleTransparency() {
    if (transparent) setPair(100, 100, true)
    else setPair(lastActive, lastInactive, true)
  }

  function save() {
    if (!loaded) return
    stateFile.setText(JSON.stringify({
      active: activePercent, inactive: inactivePercent,
      lastActive: lastActive, lastInactive: lastInactive
    }) + "\n")
  }

  function adjustRow(dir) {
    if (focusRow === "active") setPair(activePercent + dir * step, inactivePercent, false)
    else if (focusRow === "inactive") setPair(activePercent, inactivePercent + dir * step, false)
    else if (focusRow === "presets") presetIndex = Math.max(0, Math.min(presets.length - 1, presetIndex + dir))
  }

  function activateRow() {
    if (focusRow === "header") toggleTransparency()
    else if (focusRow === "presets") setBoth(presets[presetIndex], false)
    else toggleTransparency()
  }

  function moveRow(dir) {
    var idx = rows.indexOf(focusRow)
    focusRow = rows[Math.max(0, Math.min(rows.length - 1, idx + dir))]
  }

  // ---------- estado persistente ----------

  FileView {
    id: stateFile
    path: root.statePath
    printErrors: false
    // Uma instância por monitor: todas observam o mesmo arquivo e ficam em
    // sincronia quando qualquer uma muda o valor.
    watchChanges: true
    onFileChanged: reload()
    onLoaded: {
      try {
        var s = JSON.parse(text())
        // Compatível com o formato antigo { percent, lastNonFull }.
        var a = s.active !== undefined ? s.active : s.percent
        var i = s.inactive !== undefined ? s.inactive : s.percent
        var la = s.lastActive !== undefined ? s.lastActive : s.lastNonFull
        var li = s.lastInactive !== undefined ? s.lastInactive : s.lastNonFull
        if (la) root.lastActive = root.clamp(la)
        if (li) root.lastInactive = root.clamp(li)
        if (a) root.activePercent = root.clamp(a)
        if (i) root.inactivePercent = root.clamp(i)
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
    function up(): string { root.shift(root.step, true); return String(root.activePercent) }
    function down(): string { root.shift(-root.step, true); return String(root.activePercent) }
    function reset(): string { root.setPair(100, 100, true); return "100" }
    function toggle(): string { root.toggleTransparency(); return String(root.activePercent) }
    function set(value: string): string { root.setBoth(Number(value), true); return String(root.activePercent) }
    function active(value: string): string { root.setPair(Number(value), root.inactivePercent, true); return String(root.activePercent) }
    function inactive(value: string): string { root.setPair(root.activePercent, Number(value), true); return String(root.inactivePercent) }
    function get(): string { return root.activePercent + " " + root.inactivePercent }
    function open(): void { root.open() }
    function close(): void { root.close() }
    function panel(): void { root.toggle() }
  }

  // ---------- botão da barra ----------

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.icon()
    active: root.transparent
    tooltipText: root.opened ? "" : "Opacidade: " + root.describe(root.activePercent, root.inactivePercent)
    onPressed: function(b) {
      if (b === Qt.RightButton) root.toggleTransparency()
      else root.toggle()
    }
    onWheelMoved: function(delta) {
      var wheel = Util.wheelSteps(root.wheelAccumulator, delta)
      root.wheelAccumulator = wheel.remainder
      if (wheel.steps !== 0) root.shift(wheel.steps * root.step, true)
    }
  }

  // ---------- bandeja ----------

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(340))
    contentHeight: panel.fittedContentHeight(panelColumn.implicitHeight, Style.space(480))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onMoveRequested: function(dx, dy) {
        if (!root.cursorActive) { root.cursorActive = true; return }
        if (dy !== 0) root.moveRow(dy)
        else if (dx !== 0) root.adjustRow(dx)
      }
      onActivateRequested: if (root.cursorActive) root.activateRow()
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      Column {
        id: panelColumn
        width: parent.width
        spacing: Style.space(14)

        // ---- Hero: ícone · título/estado · switch ----
        Item {
          width: parent.width
          implicitHeight: Math.max(heroIcon.implicitHeight, heroLabels.implicitHeight, powerSwitch.implicitHeight)

          Text {
            id: heroIcon
            textFormat: Text.PlainText
            text: root.icon()
            color: root.bar.foreground
            font.family: root.bar.fontFamily
            font.pixelSize: Style.font.display
            opacity: root.transparent ? 1.0 : 0.6
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
          }

          ToggleSwitch {
            id: powerSwitch
            checked: root.transparent
            hasCursor: root.cursorActive && root.focusRow === "header"
            foreground: root.bar.foreground
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            onHovered: function(on) { if (on) { root.cursorActive = true; root.focusRow = "header" } }
            onToggled: root.toggleTransparency()

            PanelToolTip {
              visible: powerSwitch.containsMouse
              text: root.transparent ? "Deixar opaco" : "Restaurar transparência"
              fontFamily: root.bar.fontFamily
            }
          }

          Column {
            id: heroLabels
            anchors.left: heroIcon.right
            anchors.leftMargin: Style.space(14)
            anchors.right: parent.right
            anchors.rightMargin: powerSwitch.width + Style.space(12)
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(2)

            Text {
              text: "Opacidade"
              color: root.bar.foreground
              font.family: root.bar.fontFamily
              font.pixelSize: Style.font.title
              font.bold: true
              elide: Text.ElideRight
              width: parent.width
            }

            Text {
              textFormat: Text.PlainText
              text: root.describe(
                activeSlider.dragging ? Math.round(activeSlider.liveValue) : root.activePercent,
                inactiveSlider.dragging ? Math.round(inactiveSlider.liveValue) : root.inactivePercent
              ).toUpperCase()
              color: Qt.darker(root.bar.foreground, 1.4)
              font.family: root.bar.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1.2
              elide: Text.ElideRight
              width: parent.width
            }
          }
        }

        // ---- Janela ativa ----
        PanelSeparator { foreground: root.bar.foreground }

        OpacityRow {
          id: activeRow
          label: "JANELA ATIVA"
          row: "active"
          value: root.activePercent
          slider: activeSlider
          owner: root
          PanelSlider {
            id: activeSlider
            bar: root.bar
            anchors.fill: parent
            anchors.leftMargin: Style.space(6)
            anchors.rightMargin: Style.space(6)
            minimum: root.minPercent
            maximum: root.maxPercent
            step: root.step
            integer: true
            value: root.activePercent
            onMoved: function(v) { root.setPair(v, root.inactivePercent, false) }
            onRightClicked: root.setPair(100, root.inactivePercent, false)
          }
        }

        // ---- Janelas inativas ----
        PanelSeparator { foreground: root.bar.foreground }

        OpacityRow {
          id: inactiveRow
          label: "JANELAS INATIVAS"
          row: "inactive"
          value: root.inactivePercent
          slider: inactiveSlider
          owner: root
          PanelSlider {
            id: inactiveSlider
            bar: root.bar
            anchors.fill: parent
            anchors.leftMargin: Style.space(6)
            anchors.rightMargin: Style.space(6)
            minimum: root.minPercent
            maximum: root.maxPercent
            step: root.step
            integer: true
            value: root.inactivePercent
            onMoved: function(v) { root.setPair(root.activePercent, v, false) }
            onRightClicked: root.setPair(root.activePercent, 100, false)
          }
        }

        // ---- Presets ----
        PanelSeparator { foreground: root.bar.foreground }

        Column {
          width: parent.width
          spacing: Style.space(8)

          PanelSectionHeader {
            text: "PREDEFINIÇÕES"
            foreground: root.bar.foreground
            fontFamily: root.bar.fontFamily
          }

          ButtonGroup {
            id: presetGroup
            focusable: false
            spacing: Style.space(6)
            foreground: root.bar.foreground
            fontFamily: root.bar.fontFamily
            options: root.presets.map(function(p) { return { value: String(p), label: p + "%" } })
            value: root.activePercent === root.inactivePercent ? String(root.activePercent) : ""
            cursorIndex: root.cursorActive && root.focusRow === "presets" ? root.presetIndex : -1
            onChanged: function(v) { root.setBoth(Number(v), false) }
            onHovered: function(index, isHovered) {
              if (!isHovered) return
              root.cursorActive = true
              root.focusRow = "presets"
              root.presetIndex = index
            }
          }
        }

        Text {
          width: parent.width
          textFormat: Text.PlainText
          wrapMode: Text.WordWrap
          text: "Rodinha no ícone ajusta as duas · clique direito alterna 100%"
          color: Qt.darker(root.bar.foreground, 1.6)
          font.family: root.bar.fontFamily
          font.pixelSize: Style.font.caption
        }
      }
    }
  }

  // Cabeçalho + percentual + linha com slider, no mesmo desenho da bandeja de volume.
  component OpacityRow: Column {
    id: rowRoot
    property string label: ""
    property string row: ""
    property int value: 100
    property Item slider: null
    property var owner: null
    default property alias content: sliderSurface.children

    width: parent ? parent.width : 0
    spacing: Style.space(6)

    Item {
      width: parent.width
      implicitHeight: Math.max(header.implicitHeight, percent.implicitHeight)

      PanelSectionHeader {
        id: header
        text: rowRoot.label
        foreground: owner.bar.foreground
        fontFamily: owner.bar.fontFamily
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
      }

      Text {
        id: percent
        textFormat: Text.PlainText
        text: (rowRoot.slider && rowRoot.slider.dragging ? Math.round(rowRoot.slider.liveValue) : rowRoot.value) + "%"
        color: Qt.darker(owner.bar.foreground, 1.4)
        font.family: owner.bar.fontFamily
        font.pixelSize: Style.font.caption
        font.bold: true
        anchors.right: parent.right
        anchors.rightMargin: Style.space(6)
        anchors.verticalCenter: parent.verticalCenter
      }
    }

    CursorSurface {
      id: sliderSurface
      width: parent.width
      height: (rowRoot.slider ? rowRoot.slider.implicitHeight : Style.space(22)) + Style.spacing.controlGap
      hasCursor: owner.cursorActive && owner.focusRow === rowRoot.row
      foreground: owner.bar.foreground
      outline: true

      HoverHandler {
        onHoveredChanged: if (hovered) {
          owner.cursorActive = true
          owner.focusRow = rowRoot.row
        }
      }
    }
  }
}
