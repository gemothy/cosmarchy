import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Theme
import qs.Ui

// Quick settings: a bar button that opens a compact control center.
//   header   title + Screenshot / Lock
//   grid     4x2 toggle tiles (round icon badge fills with the accent when on)
//   sliders  screen brightness, volume (tap the speaker to mute)
// State and actions come from ~/.local/bin/cosmo-toggles:
//   status | toggle <id> | set-brightness <pct> | set-volume <pct> | mute
//   bt-list | bt-scan | bt-tap <mac> | bt-forget <mac>
// Bluetooth's "›" edge (or a hold) opens the device page.
Panel {
  id: root
  moduleName: "cosmo.toggles"
  ipcTarget: "cosmo.toggles"

  // Theme colors (qs.Commons is aliased: a bare "Color" resolves to Qt's type).
  readonly property color fg: Theme.Color.foreground
  readonly property color bg: Theme.Color.background
  readonly property color accent: Theme.Color.accent
  readonly property color dim: Qt.alpha(fg, 0.72)
  readonly property string fontFamily: root.bar ? root.bar.fontFamily : Style.font.family
  // Rounded throughout: the Cosmo's screen has rounded inner corners, and the
  // shell's own corner radius (Hyprland rounding) is 0 here.
  readonly property int radius: Style.space(10)
  readonly property int cardRadius: Style.space(18)
  readonly property int gap: Style.space(8)
  readonly property int tileH: Math.max(Style.space(54), Style.font.body * 3.6)

  readonly property var tiles: [
    { id: "wifi",       icon: "󰖩", label: "Wi-Fi" },
    { id: "bluetooth",  icon: "󰂯", label: "Bluetooth", page: "bt" },
    { id: "tailscale",  icon: "󰖂", label: "Tailscale" },
    { id: "dnd",        icon: "󰂛", label: "Silence" },
    { id: "nightlight", icon: "󰖔", label: "Night light" },
    { id: "awake",      icon: "󰅶", label: "Stay awake" },
    { id: "dictation",  icon: "󰍬", label: "Dictation" },
    { id: "haptics",    icon: "󰕦", label: "Key buzz" }
  ]

  property var state: ({})       // id -> bool, plus brightness, volume, muted
  property var busy: ({})        // id -> true while a toggle is running
  property string page: "main"   // "main" | "bt"

  // Cover commands go to the existing daemon. Radio inventory is strictly opt-in.
  property var cover: ({ available: false, label: "Checking…" })
  property string radioTask: ""
  property string simReport: "Tap to check"
  property string esimReport: "Tap to check"
  property var line: ({phase: "off"})
  readonly property bool phoneOn: line.phase !== "off" && line.phase !== "error"
  readonly property string privacyState: state.privacy || "off"
  readonly property bool restricted: privacyState!=="off" || privacyProc.running
  property bool confirmPrivacy: false
  property bool privacyError: false
  Timer { id: privacyPrompt; interval: 5500; onTriggered: root.confirmPrivacy=false }
  Process {
    id: privacyProc
    onExited: function(code) {
      root.privacyError = code!==0
      root.refresh()
      root.dataAction("status")
      privacyRefresh.restart()
    }
  }
  Timer { id: privacyRefresh; interval: 1300; onTriggered: root.refresh() }
  function changePrivacy() {
    if (privacyProc.running || privacyState==="blocking" || privacyState==="restoring") return
    if (!confirmPrivacy) {
      confirmPrivacy=true
      privacyPrompt.restart()
      return
    }
    privacyPrompt.stop()
    confirmPrivacy=false
    privacyError=false
    privacyProc.command=["cosmo-toggles","privacy",privacyState==="off" ? "on" : "off"]
    privacyProc.running=true
  }
  property string phoneNext: ""
  function phoneAction(action, digits) {
    if (action==="start" && (restricted || cell.running || radioTask!=="")) return
    if (phoneProc.running) {
      if (action==="end" || action==="stop" || action==="answer") phoneNext=action
      else if (action==="status" && !phoneNext) phoneNext=action
      return
    }
    phoneProc.digits = digits || ""
    phoneProc.command = ["cosmo-phone", action]
    phoneProc.running = true
  }
  Process {
    id: phoneProc
    property string digits: ""
    stdinEnabled: true
    onStarted: if (digits) { write(digits+"\n"); digits="" }
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var next
        try { next = JSON.parse(text) } catch(e) { next = {phase:"error"} }
        var alert = next.phase==="incoming" && root.line.phase!=="incoming"
        root.line=next
        if (alert) { root.open(); root.openPage("phone") }
      }
    }
    onExited: if (root.phoneNext) {
      var action=root.phoneNext
      root.phoneNext=""
      Qt.callLater(function(){root.phoneAction(action)})
    }
  }
  // Observe the service independently of whether the toolbar was opened.
  // Only a change signal crosses this pipe. Caller ID stays in the status read.
  Process {
    id: phoneWatch
    command: ["cosmo-phone", "watch"]
    running: true
    stdout: SplitParser {
      onRead: function(event) {
        if (event==="changed") root.phoneAction("status")
      }
    }
    onExited: restartPhoneWatch.restart()
  }
  Timer {
    id: restartPhoneWatch
    interval: 2000
    onTriggered: phoneWatch.running=true
  }
  Timer {
    interval: 1500
    repeat: true
    running: !phoneWatch.running || root.line.phase==="starting" || root.line.phase==="stopping"
    onTriggered: root.phoneAction("status")
  }
  property string nextCover: ""
  function coverAction(action) {
    if (coverProc.running) {
      if (action !== "status") nextCover = action
      return
    }
    coverProc.command = ["cosmo-toggles", "cover", action]
    coverProc.running = true
  }
  property var cell: ({available:false, running:false, label:"Offline checks"})
  property bool confirmData: false
  function dataAction(action) {
    if ((phoneOn || restricted) && action === "start") return
    if (cellProc.running || (action !== "status" && radioTask !== "")) return
    confirmData = false
    cellProc.command = ["cosmo-device-status", "cellular", action]
    cellProc.running = true
  }
  Process {
    id: cellProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { root.cell = JSON.parse(text) }
        catch (e) { root.cell = {available:false, label:"Unavailable"} }
      }
    }
  }
  Timer {
    interval: 2500; repeat: true
    running: root.opened && (root.page === "main" || root.page === "sims")
    onTriggered: if (!root.confirmData) root.dataAction("status")
  }
  Timer { interval: 8000; running: root.confirmData; onTriggered: root.confirmData = false }
  onPageChanged: confirmData = false
  function checkRadio(which) {
    if (restricted || phoneOn || cell.running || cellProc.running || radioTask !== "" || radioProc.running) return
    radioTask = which
    radioProc.command = ["cosmo-toggles", "inventory", which]
    radioProc.running = true
  }
  Process {
    id: coverProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { root.cover = JSON.parse(text) }
        catch (e) { root.cover = {available:false, label:"Cover unavailable"} }
      }
    }
    onExited: {
      if (root.nextCover !== "") {
        var action = root.nextCover
        root.nextCover = ""
        Qt.callLater(function() { root.coverAction(action) })
      }
    }
  }
  Process {
    id: radioProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var label = "Check failed · retry"
        try { label = JSON.parse(text).label || label } catch (e) {}
        if (root.radioTask === "sim") root.simReport = label
        if (root.radioTask === "esim") root.esimReport = label
        root.radioTask = ""
      }
    }
  }
  Timer {
    interval: 3500
    running: root.opened && (root.page === "main" || root.page === "cover")
    repeat: true
    onTriggered: root.coverAction("status")
  }
  IpcHandler {
    target: "cosmo.device"
    function cover(): void { root.open(); root.openPage("cover") }
    function privacyStatus(): string { return root.privacyState }
    function incomingVisible(): bool { return root.opened && root.page==="phone" && phoneView.visible && phoneView.incoming }
    function phone(): void { root.open(); root.openPage("phone") }
    function sims(): void { root.open(); root.openPage("sims") }
  }

  // Bluetooth page
  property var btDevices: []     // [{ mac, name, paired, connected }]
  property var btBusy: ({})      // mac -> true while pairing/connecting
  property bool btScanning: false

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  // ---------------------------------------------------------- helpers
  Component {
    id: procComponent
    Process {
      property var done: null
      onExited: { if (done) done(); destroy() }
    }
  }
  function run(args, done) {
    var p = procComponent.createObject(root, { command: ["cosmo-toggles"].concat(args), done: done || null })
    p.running = true
  }

  // ---------------------------------------------------------- state
  function refresh() { if (!statusProc.running) statusProc.running = true }

  Process {
    id: statusProc
    command: ["cosmo-toggles", "status"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { root.state = JSON.parse(String(text || "{}")) } catch (e) {}
        root.busy = ({})
      }
    }
  }

  function flip(id) {
    if (root.busy[id]) return
    var b = Object.assign({}, root.busy); b[id] = true; root.busy = b
    // Show the new state at once; the refresh corrects it if the change failed.
    var s = Object.assign({}, root.state); s[id] = !s[id]; root.state = s
    run(["toggle", id], function() { root.refresh(); if (id === "bluetooth") root.btRefresh() })
  }

  function setLevel(key, pct) {
    var s = Object.assign({}, root.state); s[key] = pct
    if (key === "volume") s.muted = false
    root.state = s
    run([key === "brightness" ? "set-brightness" : "set-volume", String(pct)])
  }
  function toggleMute() {
    var s = Object.assign({}, root.state); s.muted = !s.muted; root.state = s
    run(["mute"])
  }

  function runAction(cmd) {
    root.close()
    actionTimer.cmd = cmd
    actionTimer.restart()      // let the popup close before e.g. a screenshot
  }
  Timer {
    id: actionTimer
    property string cmd: ""
    interval: 250
    onTriggered: if (root.bar) root.bar.run(cmd)
  }

  // ---------------------------------------------------------- bluetooth page
  function btRefresh() { if (!btListProc.running) btListProc.running = true }

  Process {
    id: btListProc
    command: ["cosmo-toggles", "bt-list"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { root.btDevices = JSON.parse(String(text || "[]")) } catch (e) {}
      }
    }
  }

  function btScan() {
    if (root.btScanning) return
    root.btScanning = true
    run(["bt-scan"], function() { root.btScanning = false; root.btRefresh(); root.refresh() })
  }
  function btTap(mac) {
    if (root.btBusy[mac]) return
    var b = Object.assign({}, root.btBusy); b[mac] = true; root.btBusy = b
    run(["bt-tap", mac], function() {
      var nb = Object.assign({}, root.btBusy); delete nb[mac]; root.btBusy = nb
      root.btRefresh()
    })
  }
  function btForget(mac) {
    if (root.btBusy[mac]) return
    var b = Object.assign({}, root.btBusy); b[mac] = true; root.btBusy = b
    run(["bt-forget", mac], function() {
      var nb = Object.assign({}, root.btBusy); delete nb[mac]; root.btBusy = nb
      root.btRefresh()
    })
  }
  function openPage(p) {
    root.page = p
    if (p==="phone") { root.phoneAction("status"); root.dataAction("status") }
    if (p === "bt") {
      root.btRefresh()
      if (root.state.bluetooth === true) root.btScan()
    }
  }

  // Refresh only while open; nothing polls while the panel is closed.
  Timer { interval: 4000; repeat: true; running: root.opened && root.page === "main"; onTriggered: root.refresh() }
  Timer { interval: 2000; repeat: true; running: root.opened && root.page === "bt"; onTriggered: root.btRefresh() }
  onOpenedChanged: { if (opened) { refresh(); coverAction("status"); dataAction("status") } else { page = "main"; confirmPrivacy=false } }

  // ---------------------------------------------------------- bar button
  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰔡"
    tooltipText: "Quick settings"
    active: root.opened
    activeColor: root.accent
    fontSize: Style.bar.iconFont * 1.4
    opticalSize: Style.bar.iconCanvas * 1.4
    slotSize: Style.bar.iconSlot * 1.3
    onPressed: function(b) { root.toggle() }
  }

  // ---------------------------------------------------------- building blocks
  component Tile: Rectangle {
    id: tile
    readonly property bool compact: width < root.tileH * 3
    property string icon
    property string character: ""
    property string label
    property string sub: ""
    property bool on: false
    property bool pending: false
    property bool hasMore: false
    signal tapped()
    signal held()
    signal more()
    height: root.tileH
    radius: root.radius
    color: on ? Qt.alpha(root.accent, area.pressed ? 0.24 : 0.13)
              : Qt.alpha(root.fg, area.pressed ? 0.12 : 0.045)
    border.width: 1
    border.color: on ? Qt.alpha(root.accent, 0.55) : Qt.alpha(root.fg, 0.09)
    opacity: pending ? 0.6 : 1
    Behavior on color { ColorAnimation { duration: 120 } }

    Rectangle {
      id: badge
      anchors.left: parent.left
      anchors.leftMargin: Style.space(tile.compact ? 6 : 10)
      anchors.verticalCenter: parent.verticalCenter
      width: Math.round(root.tileH * 0.6); height: width
      radius: width / 2
      readonly property bool hasArt: portrait.status === Image.Ready
      color: hasArt ? "transparent" : tile.on ? root.accent : Qt.alpha(root.fg, 0.08)
      Image {
        id: portrait
        anchors.centerIn: parent
        width: Math.round(root.tileH * 0.78)
        height: width
        smooth: false
        sourceClipRect: Qt.rect(192 * 3, 0, 192, 192)
        source: tile.character === "cat" || tile.character === "cosmorca" ?
            Qt.resolvedUrl("../cosmo.home/" + tile.character + ".png") : ""
      }
      Behavior on color { ColorAnimation { duration: 120 } }
      Text {
        anchors.centerIn: parent
        visible: !badge.hasArt
        text: tile.icon
        color: tile.on ? root.bg : root.fg
        font.family: root.fontFamily
        font.pixelSize: Math.round(parent.width * 0.52)
      }
    }
    Column {
      anchors.left: badge.right
      anchors.leftMargin: Style.space(tile.compact ? 6 : 9)
      anchors.right: moreBox.visible ? moreBox.left : parent.right
      anchors.rightMargin: Style.space(2)
      anchors.verticalCenter: parent.verticalCenter
      spacing: 1
      Text {
        width: parent.width
        text: tile.label
        elide: Text.ElideRight
        color: root.fg
        font.family: root.fontFamily
        font.pixelSize: Style.font.body
        font.bold: tile.on
      }
      Text {
        width: parent.width
        text: tile.pending ? "…" : (tile.sub !== "" ? tile.sub : (tile.on ? "On" : "Off"))
        elide: Text.ElideRight
        color: tile.on ? root.accent : root.dim
        font.family: root.fontFamily
        font.pixelSize: Style.font.caption
      }
    }
    MouseArea {
      id: area
      anchors.fill: parent
      acceptedButtons: Qt.LeftButton | Qt.RightButton
      onClicked: function(mouse) { if (mouse.button === Qt.RightButton) tile.held(); else tile.tapped() }
      onPressAndHold: tile.held()
    }
    // "›" edge: opens a nested page. Separate tap target, above the main one.
    Item {
      id: moreBox
      visible: tile.hasMore
      anchors.right: parent.right
      anchors.top: parent.top
      anchors.bottom: parent.bottom
      width: Math.round(root.tileH * (tile.compact ? 0.42 : 0.54))
      Rectangle {
        anchors.fill: parent
        anchors.margins: 4
        radius: root.radius
        color: moreArea.pressed ? Qt.alpha(root.fg, 0.15) : Qt.alpha(root.fg, 0.045)
      }
      Text {
        anchors.centerIn: parent
        text: "›"
        color: tile.on ? root.accent : root.dim
        font.family: root.fontFamily
        font.pixelSize: Style.font.iconLarge * 1.3
      }
      MouseArea { id: moreArea; anchors.fill: parent; onClicked: tile.more() }
    }
  }

  // Icon + track + value. Drag or tap the track; changes apply live (throttled).
  component LevelSlider: Item {
    id: sl
    property string icon
    property int value: 0
    property bool muted: false
    property int minimum: 0
    signal moved(int pct)
    signal iconTapped()
    height: Math.round(root.tileH * 0.7)
    property int shown: dragging ? dragValue : value
    property int dragValue: 0
    property bool dragging: false

    Rectangle {
      id: iconBtn
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      width: parent.height; height: width
      radius: width / 2
      color: iconArea.pressed ? Qt.alpha(root.fg, 0.15) : Qt.alpha(root.fg, 0.06)
      Text {
        anchors.centerIn: parent
        text: sl.icon
        color: sl.muted ? root.dim : root.accent
        font.family: root.fontFamily
        font.pixelSize: Math.round(parent.width * 0.5)
      }
      MouseArea { id: iconArea; anchors.fill: parent; onClicked: sl.iconTapped() }
    }
    Text {
      id: pctText
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      width: Style.space(44)
      horizontalAlignment: Text.AlignRight
      text: sl.muted ? "muted" : sl.shown + "%"
      color: root.dim
      font.family: root.fontFamily
      font.pixelSize: Style.font.caption
    }
    Item {
      id: trackArea
      anchors.left: iconBtn.right
      anchors.leftMargin: Style.space(12)
      anchors.right: pctText.left
      anchors.rightMargin: Style.space(10)
      anchors.top: parent.top
      anchors.bottom: parent.bottom
      Rectangle {
        id: track
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width; height: Math.max(6, Math.round(sl.height * 0.18))
        radius: height / 2
        color: Qt.alpha(root.fg, 0.10)
        Rectangle {
          width: Math.max(track.height, track.width * sl.shown / 100)
          height: parent.height
          radius: parent.radius
          color: sl.muted ? root.dim : root.accent
        }
      }
      Rectangle {
        x: Math.max(0, Math.min(track.width, track.width * sl.shown / 100)) - width / 2
        anchors.verticalCenter: parent.verticalCenter
        width: Math.round(sl.height * 0.5); height: width
        radius: width / 2
        color: root.fg
        border.width: 2
        border.color: sl.muted ? root.dim : root.accent
      }
      MouseArea {
        anchors.fill: parent
        preventStealing: true
        function pct(mx) { return Math.max(sl.minimum, Math.min(100, Math.round(mx / width * 100))) }
        onPressed: function(m) { sl.dragging = true; sl.dragValue = pct(m.x); throttle.restart() }
        onPositionChanged: function(m) { sl.dragValue = pct(m.x); if (!throttle.running) throttle.restart() }
        onReleased: { throttle.stop(); sl.moved(sl.dragValue); sl.dragging = false }
        onCanceled: { throttle.stop(); sl.dragging = false }
      }
      Timer { id: throttle; interval: 120; onTriggered: sl.moved(sl.dragValue) }
    }
  }

  component PillButton: Rectangle {
    id: pill
    property string icon
    property string label: ""
    signal tapped()
    height: Math.round(root.tileH * 0.62)
    width: row.implicitWidth + Style.space(20)
    radius: height / 2
    color: pillArea.pressed ? Qt.alpha(root.fg, 0.16) : Qt.alpha(root.fg, 0.06)
    border.width: 1
    border.color: Qt.alpha(root.fg, 0.10)
    Row {
      id: row
      anchors.centerIn: parent
      spacing: Style.space(6)
      Text { text: pill.icon; color: root.fg; font.family: root.fontFamily; font.pixelSize: Style.font.iconLarge; anchors.verticalCenter: parent.verticalCenter }
      Text { visible: pill.label !== ""; text: pill.label; color: root.fg; font.family: root.fontFamily; font.pixelSize: Style.font.bodySmall; anchors.verticalCenter: parent.verticalCenter }
    }
    MouseArea { id: pillArea; anchors.fill: parent; onClicked: pill.tapped() }
  }

  // ---------------------------------------------------------- popup
  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    // Narrower than the screen and inset from its edges so the rounded
    // display corners never clip it.
    margin: Style.space(14)
    contentWidth: panel.fittedContentWidth(Style.space(640))
    // Size to the main page so the popup doesn't jump when a nested page opens.
    contentHeight: panel.fittedContentHeight(mainPage.implicitHeight)
    // KeyboardPanel's card takes Style.cornerRadius; round it here instead.
    Component.onCompleted: {
      for (var i = 0; i < panel.data.length; i++) {
        var c = panel.data[i]
        if (c && c.borderSpec !== undefined && c.radius !== undefined) c.radius = root.cardRadius
      }
    }

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onCloseRequested: root.page !== "main" ? (root.page = "main") : root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      onTextKey: function(t) { if (root.page==="phone") phoneView.enter(t) }
      onDeleteRequested: if (root.page==="phone") phoneView.enter("erase")
      PhoneView {
        id: phoneView
        anchors.fill: parent
        visible: root.page==="phone"
        fg: root.fg; bg: root.bg; accent: root.accent; family: root.fontFamily
        session: root.line
        companion: root.cover.companion || "cosmorca"
        modemBusy: root.restricted || !!root.cell.running || root.radioTask!==""
        onAction: function(name,digits) { root.phoneAction(name,digits) }
        onBack: root.page="main"
      }

      // ------------------------------------------------ main page
      Column {
        id: mainPage
        visible: root.page === "main"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: root.gap

        // header: title + actions
        Item {
          width: parent.width
          height: Math.round(root.tileH * 0.62)
          Text {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            text: "QUICK SETTINGS"
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            font.bold: true
            font.letterSpacing: 1.5
          }
          Row {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: root.gap
            PillButton { icon: "󰏲"; label: root.phoneOn ? phoneView.title : "Phone"; onTapped: root.openPage("phone") }
            PillButton { icon: "󰄀"; label: "Screenshot"; onTapped: root.runAction("omarchy capture screenshot") }
            PillButton { icon: "󰌾"; label: "Lock"; onTapped: root.runAction("omarchy system lock") }
          }
        }

        Grid {
          id: grid
          width: parent.width
          columns: 4
          columnSpacing: root.gap
          rowSpacing: root.gap
          Repeater {
            model: root.tiles
            Tile {
              required property var modelData
              width: (grid.width - 3 * grid.columnSpacing) / 4
              enabled: !root.restricted || !["wifi","bluetooth"].includes(modelData.id)
              sub: enabled ? "" : "Blocked"
              icon: modelData.icon
              label: modelData.label
              hasMore: modelData.page !== undefined
              on: root.state[modelData.id] === true
              pending: root.busy[modelData.id] === true
              onTapped: root.flip(modelData.id)
              onHeld: if (modelData.page) root.openPage(modelData.page)
              onMore: root.openPage(modelData.page)
            }
          }
        }

        Row {
          width: parent.width
          spacing: root.gap
          Tile {
            width: (parent.width - 2*root.gap) / 3
            icon: "󰒃"
            label: "Privacy mode"
            on: root.privacyState==="on"
            pending: privacyProc.running
            sub: root.confirmPrivacy ? (root.privacyState==="off" ?
                   (root.phoneOn ? "Stop phone too?" : "Block radios?") : "Restore radios?") :
                 root.privacyError ? "Check radios" :
                 ({"off":"Off", "on":"Radios blocked", "partial":"Check radios",
                   "blocking":"Blocking…", "restoring":"Restoring…"})[root.privacyState] || "Check radios"
            onTapped: root.changePrivacy()
          }
          Tile {
            width: (parent.width - 2*root.gap) / 3
            icon: "󰍹"; label: "Cover display"
            character: root.cover.companion || ""
            sub: root.cover.label
            on: root.cover.on === true
            hasMore: true
            onTapped: if (root.cover.available) root.coverAction("toggle")
            onHeld: root.openPage("cover")
            onMore: root.openPage("cover")
          }
          Tile {
            width: (parent.width - 2*root.gap) / 3
            icon: "󰒧"; label: root.cell.available ? "Mobile & SIMs" : "SIM & eSIM"
            sub: root.radioTask !== "" ? "Checking offline…" : root.cell.label
            on: !!root.cell.online
            hasMore: true
            onTapped: root.openPage("sims")
            onHeld: root.openPage("sims")
            onMore: root.openPage("sims")
          }
        }

        // sliders
        Rectangle {
          width: parent.width
          height: sliders.implicitHeight + 2 * Style.space(6)
          radius: root.radius
          color: Qt.alpha(root.fg, 0.045)
          border.width: 1
          border.color: Qt.alpha(root.fg, 0.09)
          Column {
            id: sliders
            anchors.fill: parent
            anchors.margins: Style.space(6)
            spacing: Style.space(2)
            LevelSlider {
              width: parent.width
              icon: "󰃠"
              minimum: 1
              value: root.state.brightness || 0
              onMoved: function(p) { root.setLevel("brightness", p) }
              onIconTapped: root.setLevel("brightness", (root.state.brightness || 0) > 50 ? 30 : 100)
            }
            LevelSlider {
              width: parent.width
              icon: root.state.muted ? "󰝟" : "󰕾"
              muted: root.state.muted === true
              value: root.state.volume || 0
              onMoved: function(p) { root.setLevel("volume", p) }
              onIconTapped: root.toggleMute()
            }
          }
        }
      }

      Column {
        id: devicePage
        readonly property bool isCover: root.page === "cover"
        visible: isCover || root.page === "sims"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        readonly property bool compact: isCover && !!root.cover.companion
        spacing: compact ? root.gap : root.gap + Style.space(4)
        Row {
          spacing: root.gap
          PillButton { icon: "‹"; label: "Back"; onTapped: root.page = "main" }
          PillButton {
            visible: !devicePage.isCover
            icon: "＋"; label: "Add eSIM"
            enabled: !root.restricted && !root.phoneOn && !root.cell.running && !root.radioTask && !root.confirmData
            opacity: enabled ? 1 : 0.5
            onTapped: root.runAction("cosmo-esim")
          }
          Text {
            anchors.verticalCenter: parent.verticalCenter
            text: devicePage.isCover ? "COVER DISPLAY" : root.cell.available ? "MOBILE DATA & SIMS" : "SIM & ESIM"
            color: root.accent; font.family: root.fontFamily
            font.pixelSize: Style.font.caption; font.bold: true; font.letterSpacing: 1.5
          }
        }
        Rectangle {
          width: parent.width; height: root.tileH + (devicePage.compact ? 0 : Style.space(12))
          radius: root.radius
          color: Qt.alpha(root.accent, 0.09)
          border.width: 1; border.color: Qt.alpha(root.accent, 0.25)
          Column {
            anchors.verticalCenter: parent.verticalCenter
            x: Style.space(14); width: parent.width - 2*x; spacing: Style.space(4)
            Text {
              width: parent.width; elide: Text.ElideRight
              text: devicePage.isCover ? root.cover.label :
                    (root.radioTask === "" ? (root.cell.available ? root.cell.label : "Offline checks") : (root.radioTask === "sim" ? "Checking physical SIM…" : "Reading eSIM profiles…"))
              color: root.fg; font.family: root.fontFamily; font.pixelSize: Style.font.body; font.bold: true
            }
            Text {
              width: parent.width; wrapMode: Text.WordWrap
              text: devicePage.isCover ? (root.cover.policy === "off" ? "Tap Wake to return to Auto. Your companion will appear on wake." :
                    root.cover.policy === "on" ? "The cover stays on until you close the lid or choose Auto." :
                    "Auto stays on while charging and sleeps after 30 seconds on battery.") :
                    root.phoneOn ? "Turn off Phone to use mobile data or check SIMs." :
                    root.cell.running ? "Wi-Fi takes priority. Data stops before sleep. MB counts this session." :
                    root.cell.available && !root.radioTask ? "Lucky Mobile · physical SIM. Apps can use paid data when Wi-Fi drops." :
                    "Checks temporarily power the modem in flight mode. Profiles stay unchanged."
              color: root.fg; font.family: root.fontFamily; font.pixelSize: Style.font.bodySmall
            }
          }
        }
        Tile {
          width: parent.width
          visible: !devicePage.isCover && !!root.cell.available
          enabled: !root.restricted && !root.phoneOn && root.radioTask === "" && !cellProc.running && !root.cell.stopping
          opacity: enabled ? 1 : 0.6
          icon: "󰢾"
          label: root.cell.running ? "Turn off mobile data" :
                 root.confirmData ? "Tap again to connect" : "Turn on mobile data"
          sub: root.cell.running ? "Disconnect this session" :
               root.confirmData ? "Allow apps to use your data plan" : "LTE · off after sleep or restart"
          on: !!root.cell.running
          onTapped: {
            if (root.cell.running) root.dataAction("stop")
            else if (root.confirmData) root.dataAction("start")
            else root.confirmData = true
          }
        }
        Grid {
          width: parent.width; columns: 2; spacing: root.gap
          Repeater {
            model: devicePage.isCover ? [
              {key:"auto", icon:"󰚥", name:"Auto", hint:"Follow charging"},
              {key:"wake", icon:"󰖨", name:"Wake", hint:"Return to auto"},
              {key:"on", icon:"󰍹", name:"Keep on", hint:"Until lid closes"},
              {key:"off", icon:"󰶐", name:"Turn off", hint:"Until lid closes"}
            ].concat(root.cover.companion ? [
              {key:"cat", icon:"󰄛", name:"Astro Cat", hint:"Home + cover"},
              {key:"cosmorca", icon:"󰈺", name:"Cosmorca", hint:"Home + cover"}
            ] : []) : [
              {key:"sim", icon:"󰒧", name:"Physical SIM", hint:root.simReport},
              {key:"esim", icon:"󰘚", name:"eSIM", hint:root.esimReport}
            ]
            Tile {
              required property var modelData
              width: (devicePage.width - root.gap) / 2
              icon: modelData.icon; label: modelData.name
              readonly property bool isPet: modelData.key === "cat" || modelData.key === "cosmorca"
              character: isPet ? modelData.key : ""
              sub: isPet && on ? (root.cover.synced ? "✓ Home + cover" :
                    root.cover.on ? "Syncing…" : "Selected · on wake") :
                    root.radioTask === modelData.key ? "Checking…" : modelData.hint
              on: devicePage.isCover ? (root.cover.policy === modelData.key || root.cover.companion === modelData.key) : root.radioTask === modelData.key
              enabled: devicePage.isCover ? root.cover.available === true : !root.restricted && !root.phoneOn && root.radioTask === "" && !root.cell.running && !root.confirmData
              opacity: enabled || on ? 1 : 0.6
              onTapped: {
                if (devicePage.isCover) root.coverAction(modelData.key)
                else root.checkRadio(modelData.key)
              }
            }
          }
        }
        Text {
          width: parent.width; wrapMode: Text.WordWrap
          text: devicePage.isCover ? "Use the same button beside the cover to turn it off and wake it again." :
                root.cell.running ? "Turn off mobile data to run offline SIM checks." :
                "SIM checks run in flight mode and leave profiles unchanged."
          color: root.dim; font.family: root.fontFamily; font.pixelSize: Style.font.bodySmall
        }
      }

      // ------------------------------------------------ bluetooth page
      Item {
        id: btPage
        visible: root.page === "bt"
        anchors.fill: parent

        Item {
          id: btHeader
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.top: parent.top
          height: Math.round(root.tileH * 0.62)
          Row {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            spacing: root.gap
            PillButton { icon: "‹"; label: "Back"; onTapped: root.page = "main" }
            Text {
              anchors.verticalCenter: parent.verticalCenter
              text: "BLUETOOTH"
              color: root.accent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1.5
            }
          }
          Row {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: root.gap
            PillButton {
              icon: "󰑐"
              label: root.btScanning ? "Scanning…" : "Scan"
              opacity: !root.btScanning && root.state.bluetooth === true ? 1 : 0.5
              onTapped: if (root.state.bluetooth === true) root.btScan()
            }
            PillButton {
              icon: "󰂯"
              label: root.busy.bluetooth ? "…" : (root.state.bluetooth === true ? "On" : "Off")
              color: root.state.bluetooth === true ? Qt.alpha(root.accent, 0.25) : Qt.alpha(root.fg, 0.06)
              onTapped: root.flip("bluetooth")
            }
          }
        }

        Text {
          anchors.top: btHeader.bottom
          anchors.topMargin: Style.space(12)
          anchors.left: parent.left
          anchors.right: parent.right
          visible: root.btDevices.length === 0
          wrapMode: Text.WordWrap
          text: root.state.bluetooth !== true ? "Bluetooth is off. Tap On to turn it on."
              : root.btScanning ? "Looking for devices…"
              : "No devices yet. Put your device in pairing mode and tap Scan."
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.body
        }

        ListView {
          anchors.top: btHeader.bottom
          anchors.topMargin: Style.space(10)
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.bottom: btHint.top
          anchors.bottomMargin: Style.space(6)
          clip: true
          spacing: Style.space(6)
          model: root.btDevices
          delegate: Tile {
            required property var modelData
            width: ListView.view.width
            icon: modelData.connected ? "󰂱" : "󰂯"
            label: modelData.name
            on: modelData.connected
            pending: root.btBusy[modelData.mac] === true
            sub: root.btBusy[modelData.mac] === true ? "Working…"
               : modelData.connected ? "Connected · tap to disconnect"
               : modelData.paired ? "Paired · tap to connect"
               : "Tap to pair"
            onTapped: root.btTap(modelData.mac)
            onHeld: if (modelData.paired) root.btForget(modelData.mac)
          }
        }

        Text {
          id: btHint
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.bottom: parent.bottom
          text: "Hold a paired device to forget it."
          color: Qt.alpha(root.fg, 0.45)
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
        }
      }
    }
  }
}
