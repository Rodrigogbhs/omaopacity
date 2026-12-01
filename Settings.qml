import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Column {
  id: root
  required property var manager
  required property var strings
  required property var bar
  property var scroller: null
  property int appActive: 100
  property int appInactive: 85
  signal done()
  spacing: Style.space(10)
  function focusFirst() { focusButton.forceActiveFocus() }
  function reveal(item) {
    if (!scroller) return
    var point = item.mapToItem(scroller.contentItem, 0, 0)
    if (point.y < scroller.contentY) scroller.contentY = Math.max(0, point.y)
    else if (point.y + item.height > scroller.contentY + scroller.height)
      scroller.contentY = Math.min(scroller.contentHeight - scroller.height, point.y + item.height - scroller.height)
  }
  Keys.onEscapePressed: root.done()

  PanelSectionHeader { text: root.strings.t("profiles"); foreground: root.bar.foreground; fontFamily: root.bar.fontFamily }
  Button {
    id: focusButton
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    text: root.strings.t("focus").arg(Commons.I18n.formatNumber(100)).arg(Commons.I18n.formatNumber(65))
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.manager.setPair(100, 65, false)
  }
  Flow {
    width: parent.width
    spacing: Style.space(5)
    Repeater {
      model: Object.keys(root.manager.profiles)
      Button {
        required property string modelData
        width: Math.min(implicitWidth, parent.width)
        focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
        // Button's Text uses PlainText, including user-created profile names.
        text: modelData
        foreground: root.bar.foreground
        fontFamily: root.bar.fontFamily
        onClicked: root.manager.request({action: "profile", name: modelData})
        onRightClicked: root.manager.request({action: "delete-profile", name: modelData})
        Keys.onDeletePressed: root.manager.request({action: "delete-profile", name: modelData})
      }
    }
  }
  Row {
    width: parent.width
    spacing: Style.space(6)
    Rectangle {
      width: Math.max(60, parent.width - saveButton.implicitWidth - parent.spacing)
      height: saveButton.implicitHeight
      color: "transparent"
      border.color: Qt.darker(root.bar.foreground, 1.8)
      TextInput {
        id: profileName
        anchors.fill: parent
        anchors.margins: Style.space(6)
        maximumLength: 48
        clip: true
        selectByMouse: true
        onActiveFocusChanged: if (activeFocus) root.reveal(this)
        color: root.bar.foreground
        font.family: root.bar.fontFamily
        font.pixelSize: Style.font.body
        onAccepted: saveButton.clicked()
        Text {
          anchors.fill: parent
          visible: profileName.text === "" && !profileName.activeFocus
          textFormat: Text.PlainText
          text: root.strings.t("profileName")
          color: Qt.darker(root.bar.foreground, 1.5)
          font: profileName.font
          elide: Text.ElideRight
        }
      }
    }
    Button {
      id: saveButton
      focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
      text: root.strings.t("save")
      foreground: root.bar.foreground
      fontFamily: root.bar.fontFamily
      enabled: profileName.text.trim() !== ""
      onClicked: {
        root.manager.request({action: "save-profile", name: profileName.text.trim()})
        profileName.text = ""
      }
    }
  }
  Text {
    width: parent.width
    textFormat: Text.PlainText
    wrapMode: Text.WordWrap
    text: root.strings.t("profileHint")
    color: Qt.darker(root.bar.foreground, 1.4)
    font.family: root.bar.fontFamily
    font.pixelSize: Style.font.caption
  }
  PanelSeparator { foreground: root.bar.foreground }
  PreferenceRow {
    label: root.strings.t("step").arg(Commons.I18n.formatNumber(root.manager.step))
    onDecrease: root.manager.setPreference("step", Math.max(1, root.manager.step - 1))
    onIncrease: root.manager.setPreference("step", Math.min(100, root.manager.step + 1))
  }
  PreferenceRow {
    label: root.strings.t("minimum").arg(Commons.I18n.formatNumber(root.manager.minPercent))
    onDecrease: root.manager.setPreference("min", Math.max(5, root.manager.minPercent - 5))
    onIncrease: root.manager.setPreference("min", Math.min(100, root.manager.minPercent + 5))
  }
  Button {
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    text: root.strings.t("osd").arg(root.strings.t(root.manager.showOsd ? "on" : "off"))
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.manager.setPreference("osd", !root.manager.showOsd)
  }
  Button {
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    text: root.strings.t("indicator").arg(root.strings.t(root.manager.indicator ? "on" : "off"))
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.manager.setPreference("indicator", !root.manager.indicator)
  }
  Button {
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    enabled: root.manager.capabilities.blur === true
    text: root.strings.t("blur").arg(root.strings.t(root.manager.state.currentBlur ? "on" : "off"))
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.manager.request({action: "blur", enabled: !root.manager.state.currentBlur})
  }
  PanelSeparator { foreground: root.bar.foreground }
  PanelSectionHeader { text: root.strings.t("application"); foreground: root.bar.foreground; fontFamily: root.bar.fontFamily }
  Rectangle {
    width: parent.width
    height: Style.space(34)
    color: "transparent"
    border.color: Qt.darker(root.bar.foreground, 1.8)
    TextInput {
      id: applicationClass
      anchors.fill: parent
      anchors.margins: Style.space(6)
      maximumLength: 255
      onTextChanged: {
        var pair = root.manager.apps[text]
        root.appActive = pair ? pair.active : root.manager.activePercent
        root.appInactive = pair ? pair.inactive : root.manager.inactivePercent
      }
      clip: true
      selectByMouse: true
        onActiveFocusChanged: if (activeFocus) root.reveal(this)
      color: root.bar.foreground
      font.family: root.bar.fontFamily
      font.pixelSize: Style.font.body
      Text {
        anchors.fill: parent
        visible: applicationClass.text === "" && !applicationClass.activeFocus
        textFormat: Text.PlainText
        text: root.strings.t("classPlaceholder")
        color: Qt.darker(root.bar.foreground, 1.5)
        font: applicationClass.font
        elide: Text.ElideRight
      }
    }
  }
  Text {
    width: parent.width
    textFormat: Text.PlainText
    text: root.strings.t("appActive").arg(Commons.I18n.formatNumber(root.appActive))
    color: root.bar.foreground
    font.family: root.bar.fontFamily
    font.pixelSize: Style.font.caption
  }
  PanelSlider {
    width: parent.width
    bar: root.bar
    minimum: root.manager.minPercent
    maximum: 100
    step: root.manager.step
    integer: true
    value: root.appActive
    enabled: root.manager.capabilities.apps === true
    activeFocusOnTab: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    onMoved: function(v) { root.appActive = Math.round(v) }
    onRightClicked: root.appActive = 100
    Keys.onPressed: function(event) {
      var key = Commons.Util.readingKey(event)
      if (key !== Qt.Key_Left && key !== Qt.Key_Right) return
      root.appActive = Math.max(root.manager.minPercent, Math.min(100, root.appActive + (key === Qt.Key_Right ? 1 : -1) * root.manager.step))
      event.accepted = true
    }
  }
  Text {
    width: parent.width
    textFormat: Text.PlainText
    text: root.strings.t("appInactive").arg(Commons.I18n.formatNumber(root.appInactive))
    color: root.bar.foreground
    font.family: root.bar.fontFamily
    font.pixelSize: Style.font.caption
  }
  PanelSlider {
    width: parent.width
    bar: root.bar
    minimum: root.manager.minPercent
    maximum: 100
    step: root.manager.step
    integer: true
    value: root.appInactive
    enabled: root.manager.capabilities.apps === true
    activeFocusOnTab: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    onMoved: function(v) { root.appInactive = Math.round(v) }
    onRightClicked: root.appInactive = 100
    Keys.onPressed: function(event) {
      var key = Commons.Util.readingKey(event)
      if (key !== Qt.Key_Left && key !== Qt.Key_Right) return
      root.appInactive = Math.max(root.manager.minPercent, Math.min(100, root.appInactive + (key === Qt.Key_Right ? 1 : -1) * root.manager.step))
      event.accepted = true
    }
  }
  Button {
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    enabled: root.manager.capabilities.apps === true && applicationClass.text !== ""
    text: root.strings.t("saveApp")
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.manager.request({action: "app", "class": applicationClass.text, active: root.appActive, inactive: root.appInactive})
  }
  Flow {
    width: parent.width
    spacing: Style.space(5)
    Repeater {
      model: Object.keys(root.manager.apps)
      Button {
        required property string modelData
        width: Math.min(implicitWidth, parent.width)
        focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
        text: root.strings.t("removeApp").arg(modelData)
        foreground: root.bar.foreground
        fontFamily: root.bar.fontFamily
        onClicked: root.manager.request({action: "remove-app", "class": modelData})
      }
    }
  }
  Text {
    width: parent.width
    textFormat: Text.PlainText
    wrapMode: Text.WordWrap
    text: root.strings.t(root.manager.capabilities.apps ? "appHint" : "appsUnsupported")
    color: Qt.darker(root.bar.foreground, 1.4)
    font.family: root.bar.fontFamily
    font.pixelSize: Style.font.caption
  }
  Button {
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    text: root.strings.t("restore")
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.manager.request({action: "restore"})
  }
  Text {
    width: parent.width
    textFormat: Text.PlainText
    wrapMode: Text.WordWrap
    text: root.strings.t(root.manager.state.paused ? "restored" : "restoreHint")
    color: Qt.darker(root.bar.foreground, 1.4)
    font.family: root.bar.fontFamily
    font.pixelSize: Style.font.caption
  }
  Button {
    width: parent.width
    focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this)
    text: root.strings.t("done")
    foreground: root.bar.foreground
    fontFamily: root.bar.fontFamily
    onClicked: root.done()
  }

  component PreferenceRow: Row {
    property string label: ""
    signal decrease()
    signal increase()
    width: parent.width
    spacing: Style.space(6)
    Text {
      width: parent.width - minus.implicitWidth - plus.implicitWidth - parent.spacing * 2
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: parent.label
      color: root.bar.foreground
      font.family: root.bar.fontFamily
      font.pixelSize: Style.font.body
      wrapMode: Text.WordWrap
    }
    Button { id: minus; text: "−"; focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this); foreground: root.bar.foreground; onClicked: parent.decrease() }
    Button { id: plus; text: "+"; focusable: true
    onActiveFocusChanged: if (activeFocus) root.reveal(this); foreground: root.bar.foreground; onClicked: parent.increase() }
  }
}
