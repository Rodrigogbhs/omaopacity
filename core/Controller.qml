pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.Commons as Commons

// One writer and one IPC target for every monitor. The helper owns atomic
// persistence, compositor snapshots and checked, time-bounded hyprctl calls.
Item {
  id: root
  property var clients: []
  property var inlineSettings: ({})
  property var state: ({})
  property var capabilities: ({})
  property var queue: []
  property var pendingPair: null
  property var currentRequest: null
  property var response: null
  property bool loaded: false
  property bool busy: false
  property string error: ""
  property int activePercent: 100
  property int inactivePercent: 100
  property int lastActive: 90
  property int lastInactive: 85
  property bool wantOsd: false
  property string backend: "hyprlang"
  readonly property bool transparent: activePercent < 100 || inactivePercent < 100
  readonly property string helperPath: decodeURIComponent(String(Qt.resolvedUrl("../backend/omaopacity.py"))).replace(/^file:\/\//, "")
  readonly property var preferences: state.preferences || ({})
  readonly property int step: bounded(option("step", 5), 1, 100, 5)
  readonly property int minPercent: bounded(option("min", 20), 5, 100, 20)
  readonly property bool showOsd: option("osd", true) !== false
  readonly property bool indicator: option("indicator", false) === true
  readonly property var profiles: state.profiles || ({})
  readonly property var apps: state.apps || ({})
  readonly property var presets: {
    var values = inlineSettings.presets || [100, 90, 80, 70, 60]
    if (!Array.isArray(values)) values = [100, 90, 80, 70, 60]
    return values.filter(function(v) { return typeof v === "number" && isFinite(v) && v >= 5 && v <= 100 })
      .slice(0, 6).map(function(v) { return root.clamp(v) })
  }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("../i18n") }

  function bounded(value, low, high, fallback) {
    return typeof value === "number" && isFinite(value) ? Math.max(low, Math.min(high, Math.round(value))) : fallback
  }
  function option(name, fallback) {
    if (preferences[name] !== undefined) return preferences[name]
    return inlineSettings[name] !== undefined ? inlineSettings[name] : fallback
  }
  function clamp(value) { return bounded(value, minPercent, 100, activePercent) }
  function icon() { return !transparent ? "󰖌" : activePercent <= 50 ? "󰖐" : "󰖎" }
  function attach(client, settings) {
    if (clients.indexOf(client) >= 0) return
    clients = clients.concat([client])
    configure(settings)
    if (clients.length === 1 && !loaded && !busy) request({action: "start"})
  }
  function detach(client) {
    clients = clients.filter(function(c) { return c !== client })
    // No destructor subprocess: shell hot reload and removal do not offer a
    // reliable asynchronous teardown hook. Explicit restore is acknowledged.
  }
  function configure(settings) {
    inlineSettings = settings || ({})
    var selected = inlineSettings.backend
    backend = selected === "lua" || selected === "hyprlang" ? selected : (Hyprland.usingLua ? "lua" : "hyprlang")
  }
  function setPair(a, i, osd) {
    if (!loaded || typeof a !== "number" || !isFinite(a) || typeof i !== "number" || !isFinite(i)) return false
    activePercent = clamp(a)
    inactivePercent = clamp(i)
    if (transparent) { lastActive = activePercent; lastInactive = inactivePercent }
    pendingPair = {action: "apply", active: activePercent, inactive: inactivePercent}
    wantOsd = wantOsd || !!osd
    // Fixed window throttle with a final trailing value; never restart this
    // timer for each input, otherwise a long drag would never reach Hyprland.
    if (!applyTimer.running && !reloadTimer.running) applyTimer.start()
    return true
  }
  function shift(delta, osd) {
    // Clamp the delta as a pair, preserving the gap at either boundary.
    var moved = Math.max(minPercent - Math.min(activePercent, inactivePercent), Math.min(100 - Math.max(activePercent, inactivePercent), delta))
    return setPair(activePercent + moved, inactivePercent + moved, osd)
  }
  function toggleTransparency() { return transparent ? setPair(100, 100, true) : setPair(lastActive, lastInactive, true) }
  function flushPair() {
    applyTimer.stop()
    if (!pendingPair) return
    var pair = pendingPair
    pendingPair = null
    // Collapse queued slider updates while one transaction is in flight.
    if (queue.length && queue[queue.length - 1].action === "apply") queue = queue.slice(0, -1)
    queue = queue.concat([pair])
    pump()
  }
  function request(payload) {
    if (payload.action === "reapply") {
      queue = [payload].concat(queue)
      pump()
      return true
    }
    if (payload.action === "restore") {
      applyTimer.stop(); reloadTimer.stop(); pendingPair = null; wantOsd = false
      queue = []
    } else flushPair()
    if (queue.length >= 24) { error = "Too many pending requests"; return false }
    queue = queue.concat([payload])
    pump()
    return true
  }
  function pump() {
    if (busy || !queue.length) return
    busy = true
    currentRequest = queue[0]
    queue = queue.slice(1)
    var payload = Object.assign({}, currentRequest, {backend: backend, settings: {min: minPercent, step: step}})
    response = null
    runner.command = ["python3", helperPath, JSON.stringify(payload)]
    runner.running = true
    watchdog.restart()
  }
  function finish(exitCode) {
    watchdog.stop()
    var result = response
    if (result && result.state) {
      state = result.state
      if (!pendingPair && !queue.some(function(p) { return p.action === "apply" })) {
        activePercent = bounded(state.active, 5, 100, activePercent)
        inactivePercent = bounded(state.inactive, 5, 100, inactivePercent)
        lastActive = bounded(state.lastActive, 5, 100, 90)
        lastInactive = bounded(state.lastInactive, 5, 100, 85)
      }
      loaded = true
    }
    if (result && result.capabilities && (result.capabilities.global || currentRequest.action === "start" || currentRequest.action === "reapply")) capabilities = result.capabilities
    if (exitCode !== 0 || !result || result.ok !== true) {
      error = result && result.error ? (String(result.error) + (result.detail ? ": " + String(result.detail) : "")).slice(0, 600) : "Opacity helper failed (exit " + exitCode + ")"
      wantOsd = false
    } else {
      error = ""
      if (wantOsd && !pendingPair && !queue.length) { wantOsd = false; showFeedback() }
    }
    busy = false
    if (currentRequest.action === "reapply" && pendingPair) applyTimer.restart()
    Qt.callLater(pump)
  }
  function showFeedback() {
    if (!showOsd || clients.some(function(c) { return c.opened })) return
    feedback.command = ["omarchy-shell", "osd", "show", JSON.stringify({icon: icon(), message: strings.t("title"), value: activePercent, max: 100, progressText: Commons.I18n.formatNumber(activePercent) + "%"})]
    if (!feedback.running) feedback.running = true
  }
  function setPreference(name, value) {
    var values = {}; values[name] = value
    return request({action: "settings", preferences: values})
  }
  function panelAction(mode) {
    if (!clients.length) return
    var client = clients[0]
    var focused = Hyprland.focusedMonitor
    for (var i = 0; i < clients.length; i++) {
      var window = clients[i].QsWindow.window
      if (window && window.screen && focused && window.screen.name === focused.name) client = clients[i]
    }
    if (mode === "open") client.open()
    else if (mode === "close") clients.forEach(function(c) { c.close() })
    else client.toggle()
  }

  Timer { id: applyTimer; interval: 80; onTriggered: root.flushPair() }
  Timer {
    id: reloadTimer; interval: 180
    onTriggered: {
      if (root.loaded && !root.state.paused) root.request({action: "reapply", freshBaseline: true})
      else if (root.pendingPair) root.flushPair()
    }
  }
  Timer {
    id: watchdog; interval: 20000
    onTriggered: {
      root.error = "Opacity helper timed out"
      if (runner.running) runner.signal(9)
      else root.finish(-1)
    }
  }
  Process {
    id: runner
    stdout: StdioCollector {
      onStreamFinished: {
        try { root.response = JSON.parse(text) } catch (e) { root.response = null }
      }
    }
    stderr: StdioCollector {}
    onExited: function(exitCode) { Qt.callLater(function() { root.finish(exitCode) }) }
  }
  Process {
    id: feedback
    stdout: StdioCollector {}
    stderr: StdioCollector {}
  }
  Connections {
    target: Hyprland
    function onRawEvent(event) {
      if (event && event.name === "configreloaded") {
        // Re-capture the theme before any queued local adjustments.
        applyTimer.stop()
        if (!root.pendingPair && root.queue.some(function(p) { return p.action === "apply" }))
          root.pendingPair = {action: "apply", active: root.activePercent, inactive: root.inactivePercent}
        root.queue = root.queue.filter(function(p) { return p.action !== "reapply" && p.action !== "apply" })
        reloadTimer.restart()
      }
    }
  }
  IpcHandler {
    target: "omaopacity"
    function up(): string { root.shift(root.step, true); return String(root.activePercent) }
    function down(): string { root.shift(-root.step, true); return String(root.activePercent) }
    function reset(): string { root.setPair(100, 100, true); return String(root.activePercent) }
    function toggle(): string { root.toggleTransparency(); return String(root.activePercent) }
    function set(value: string): string { return root.setPair(Number(value), Number(value), true) ? String(root.activePercent) : "error: invalid value or not ready" }
    function active(value: string): string { return root.setPair(Number(value), root.inactivePercent, true) ? String(root.activePercent) : "error: invalid value or not ready" }
    function inactive(value: string): string { return root.setPair(root.activePercent, Number(value), true) ? String(root.inactivePercent) : "error: invalid value or not ready" }
    function get(): string { return root.activePercent + " " + root.inactivePercent }
    function status(): string { return JSON.stringify({ready: root.loaded, busy: root.busy || !!root.pendingPair || root.queue.length > 0 || reloadTimer.running, pending: root.queue.length + (root.pendingPair ? 1 : 0), error: root.error, backend: root.backend, state: root.state, capabilities: root.capabilities}) }
    function restore(): string { root.request({action: "restore"}); return "queued; check status before removing" }
    function profile(name: string): string { root.request({action: "profile", name: name}); return "queued" }
    function saveProfile(name: string): string { root.request({action: "save-profile", name: name}); return "queued" }
    function deleteProfile(name: string): string { root.request({action: "delete-profile", name: name}); return "queued" }
    function blur(value: string): string {
      if (value !== "on" && value !== "off") return "error: use on or off"
      root.request({action: "blur", enabled: value === "on"}); return "queued"
    }
    function app(windowClass: string, active: string, inactive: string): string {
      root.request({action: "app", "class": windowClass, active: Number(active), inactive: Number(inactive)}); return "queued"
    }
    function removeApp(windowClass: string): string { root.request({action: "remove-app", "class": windowClass}); return "queued" }
    function open(): void { root.panelAction("open") }
    function close(): void { root.panelAction("close") }
    function panel(): void { root.panelAction("toggle") }
  }
}
