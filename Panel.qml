import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "core" as Core

// The tray stays deliberately small; all monitors use the same controller.
Panel {
  id: root
  moduleName: "omaopacity"
  manageIpc: false

  readonly property var manager: Core.Controller
  readonly property int step: manager.step
  readonly property int minPercent: manager.minPercent
  readonly property int maxPercent: 100
  readonly property var presets: manager.presets
  readonly property int activePercent: manager.activePercent
  readonly property int inactivePercent: manager.inactivePercent
  readonly property bool transparent: manager.transparent
  property real wheelAccumulator: 0
  property bool cursorActive: false
  property string focusRow: "active"
  property int presetIndex: 0
  property bool details: false
  property bool attached: false
  readonly property var rows: ["header", "active", "inactive", "presets", "settings"]

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }
  Component.onCompleted: { attached = true; manager.attach(root, settings) }
  Component.onDestruction: manager.detach(root)
  onSettingsChanged: if (attached) manager.configure(settings)
  onOpenedChanged: if (!opened) { cursorActive = false; details = false }

  function clamp(v) { return manager.clamp(v) }
  function icon() { return manager.icon() }
  function describe(a, i) {
    if (a >= 100 && i >= 100) return strings.t("opaque")
    return strings.t("pair").arg(Commons.I18n.formatNumber(a)).arg(Commons.I18n.formatNumber(i))
  }
  function setPair(a, i, osd) { manager.setPair(a, i, osd) }
  function setBoth(v, osd) { setPair(v, v, osd) }
  function shift(delta, osd) { manager.shift(delta, osd) }
  function toggleTransparency() { manager.toggleTransparency() }
  function adjustRow(dir) {
    if (focusRow === "active") setPair(activePercent + dir * step, inactivePercent, false)
    else if (focusRow === "inactive") setPair(activePercent, inactivePercent + dir * step, false)
    else if (focusRow === "presets") presetIndex = Math.max(0, Math.min(presets.length - 1, presetIndex + dir))
  }
  function activateRow() {
    if (focusRow === "settings") showSettings()
    else if (focusRow === "presets") setBoth(presets[presetIndex], false)
    else toggleTransparency()
  }
  function showSettings() {
    details = !details
    if (details) Qt.callLater(function() { settingsContent.focusFirst() })
    else keyCatcher.forceActiveFocus()
  }
  function moveRow(dir) {
    var idx = rows.indexOf(focusRow)
    focusRow = rows[Math.max(0, Math.min(rows.length - 1, idx + dir))]
  }

  // ---------- botão da barra ----------

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.icon()
    labelText: manager.indicator ? Commons.I18n.formatNumber(root.activePercent) + "%" : ""
    slotSize: manager.indicator ? Style.space(68) : Style.bar.iconSlot
    active: root.transparent
    tooltipText: root.opened ? "" : manager.error !== "" ? strings.t("errorHint") : strings.t("tooltip").arg(root.describe(root.activePercent, root.inactivePercent))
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
    contentHeight: panel.fittedContentHeight(panelColumn.implicitHeight, Style.space(650))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      blocked: root.details
      Keys.onEscapePressed: { root.details = false; root.close() }
      onMoveRequested: function(dx, dy) {
        if (!root.cursorActive) { root.cursorActive = true; return }
        if (dy !== 0) root.moveRow(dy)
        else if (dx !== 0) root.adjustRow(dx)
      }
      onActivateRequested: if (root.cursorActive) root.activateRow()
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      Flickable {
        id: scrollArea
        anchors.fill: parent
        contentWidth: width
        contentHeight: panelColumn.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds

      Column {
        id: panelColumn
        width: scrollArea.width
        spacing: Style.space(14)

        Text {
          width: parent.width
          visible: manager.error !== "" || !manager.loaded
          textFormat: Text.PlainText
          wrapMode: Text.Wrap
          text: manager.error !== "" ? strings.t("error").arg(manager.error) : strings.t("loading")
          color: root.bar.foreground
          font.family: root.bar.fontFamily
          font.pixelSize: Style.font.caption
        }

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
              text: root.transparent ? strings.t("makeOpaque") : strings.t("restoreTransparency")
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
              textFormat: Text.PlainText
              text: strings.t("title")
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
          label: strings.t("active")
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
          label: strings.t("inactive")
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
            text: strings.t("presets")
            foreground: root.bar.foreground
            fontFamily: root.bar.fontFamily
          }

          ButtonGroup {
            id: presetGroup
            focusable: false
            spacing: Style.space(6)
            foreground: root.bar.foreground
            fontFamily: root.bar.fontFamily
            options: root.presets.map(function(p) { return { value: String(p), label: Commons.I18n.formatNumber(p) + "%" } })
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

        Button {
          width: parent.width
          text: root.details ? strings.t("less") : strings.t("settings")
          foreground: root.bar.foreground
          fontFamily: root.bar.fontFamily
          hasCursor: root.cursorActive && root.focusRow === "settings"
          onClicked: root.showSettings()
          onHovered: function(on) { if (on) { root.cursorActive = true; root.focusRow = "settings" } }
        }
        Settings {
          id: settingsContent
          width: parent.width
          visible: root.details
          bar: root.bar
          manager: root.manager
          strings: strings
          scroller: scrollArea
          onDone: root.showSettings()
        }

        Text {
          width: parent.width
          textFormat: Text.PlainText
          wrapMode: Text.WordWrap
          text: strings.t("hint")
          color: Qt.darker(root.bar.foreground, 1.6)
          font.family: root.bar.fontFamily
          font.pixelSize: Style.font.caption
        }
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
        text: Commons.I18n.formatNumber(rowRoot.slider && rowRoot.slider.dragging ? Math.round(rowRoot.slider.liveValue) : rowRoot.value) + "%"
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
