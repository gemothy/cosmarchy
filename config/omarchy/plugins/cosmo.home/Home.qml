import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Theme

// PDA-style "Today" screen.
//  - Desktop copy on the Bottom layer: visible at boot and on any empty
//    workspace, underneath app windows.
//  - Pop-up copy on the Top layer, toggled by the home key / bar button
//    (omarchy-shell cosmo.home toggle). Esc or the bar button closes it.
// Data:
//  ~/.cache/cosmo/home.json     calendar + weather, written by cosmo-home-sync
//  ~/Documents/PDA/todo.md      to-dos (shared with the cosmo.pda panel)
//  ~/Documents/PDA/notes/*.md   notes (shared with the cosmo.pda panel)
Item {
  id: root

  readonly property string homeDir: Quickshell.env("HOME")
  readonly property string pdaDir: homeDir + "/Documents/PDA"

  property date now: new Date()
  readonly property string minuteKey: Qt.formatDateTime(now, "yyyy-MM-dd HH:mm")
  property bool shown: false
  // The cover service owns the choice across both views and reboots.
  property string character: "cosmorca"
  property bool coverCharging: false
  function refreshCompanion() {
    if (!choiceProc.running) choiceProc.running = true
  }
  Process {
    id: choiceProc
    command: ["cosmo-device-status", "cover", "status"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var state = {}
        try { state = JSON.parse(text) } catch (e) {}
        if (state.companion === "cat" || state.companion === "cosmorca")
          root.character = state.companion
        root.coverCharging = state.charging === true
      }
    }
  }
  Timer {
    running: root.shown || ToplevelManager.activeToplevel === null
    interval: 4000
    repeat: true
    triggeredOnStart: true
    onTriggered: root.refreshCompanion()
  }

  property var sync: ({})
  property var todos: []          // [{ done, text }]
  property var notes: []          // [{ file, title }]
  property int battery: -1
  property string batteryStatus: ""

  // ------------------------------------------------------------ clock
  Timer {
    interval: 1000; running: true; repeat: true
    onTriggered: {
      var n = new Date()
      if (n.getMinutes() !== root.now.getMinutes() || n.getDate() !== root.now.getDate()) root.now = n
    }
  }

  // ------------------------------------------------------------ calendar + weather
  FileView {
    path: root.homeDir + "/.cache/cosmo/home.json"
    watchChanges: true
    printErrors: false
    onLoaded: { try { root.sync = JSON.parse(text()) } catch (e) {} }
    onFileChanged: reload()
  }
  Process { id: syncProc; command: ["cosmo-home-sync"] }
  function refresh() {
    if (!syncProc.running) syncProc.running = true
    refreshNotes()
    batteryCap.reload(); batteryState.reload()
  }

  function pad2(n) { return (n < 10 ? "0" : "") + n }
  function dayKey(d) { return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()) }

  // Flat list for the agenda: day headers, events, and notices.
  readonly property var agendaRows: {
    var _ = minuteKey
    var cal = sync && sync.calendar ? sync.calendar : null
    var rows = []
    if (!cal) return [{ kind: "note", text: "Loading…" }]
    var today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
    var byDay = {}
    var events = cal.events || []
    for (var i = 0; i < events.length; i++) {
      var e = events[i]
      var s = new Date(e.start), en = new Date(e.end)
      var day = s < today ? today : new Date(s.getFullYear(), s.getMonth(), s.getDate())
      var k = dayKey(day)
      if (!byDay[k]) byDay[k] = []
      byDay[k].push({
        kind: "event",
        time: e.allDay ? "all day" : Qt.formatTime(s, "HH:mm"),
        title: e.title,
        where: e.location || "",
        past: en <= now && !e.allDay,
        now: s <= now && now < en && !e.allDay
      })
    }
    for (var d = 0; d < 7; d++) {
      var date = new Date(today.getFullYear(), today.getMonth(), today.getDate() + d)
      var key = dayKey(date)
      var list = byDay[key] || []
      if (d > 0 && list.length === 0) continue
      var label = d === 0 ? "Today" : d === 1 ? "Tomorrow" : Qt.formatDate(date, "dddd")
      rows.push({ kind: "day", text: label, sub: Qt.formatDate(date, "d MMM"), first: rows.length === 0 })
      if (list.length === 0) rows.push({ kind: "note", text: cal.ok ? "Nothing scheduled" : "" })
      for (var j = 0; j < list.length; j++) rows.push(list[j])
    }
    if (!cal.ok || cal.error) {
      var msg = cal.error === "No calendar link yet"
        ? "Add your Google Calendar's secret iCal link to ~/.config/cosmo/calendar.conf"
        : cal.error === "Calendar libraries not installed"
          ? "Install python-icalendar and python-recurring-ical-events"
          : "Calendar " + cal.error + ", showing the last copy"
      rows.push({ kind: "warn", text: msg })
    } else if (rows.length === 2 && events.length === 0) {
      rows.push({ kind: "note", text: "Nothing in the next 7 days" })
    }
    return rows
  }

  readonly property string syncedText: {
    if (!sync || !sync.updated) return ""
    return "synced " + Qt.formatTime(new Date(sync.updated), "HH:mm")
  }

  // ------------------------------------------------------------ to-dos
  FileView {
    id: todoFile
    path: root.pdaDir + "/todo.md"
    watchChanges: true
    printErrors: false
    onLoaded: root.parseTodos(text())
    onFileChanged: reload()
  }
  function parseTodos(raw) {
    var out = []
    var lines = String(raw || "").split("\n")
    for (var i = 0; i < lines.length; i++) {
      var m = lines[i].match(/^\s*[-*]\s+\[( |x|X)\]\s+(.*)$/)
      if (m) out.push({ done: m[1] !== " ", text: m[2] })
    }
    root.todos = out
  }
  // Same file format the cosmo.pda panel writes.
  function writeTodos(t) {
    todos = t
    var s = "# To-do\n\n"
    for (var j = 0; j < t.length; j++) s += "- [" + (t[j].done ? "x" : " ") + "] " + t[j].text + "\n"
    todoFile.setText(s)
  }
  function toggleTodo(i) {
    var t = todos.slice()
    t[i] = { done: !t[i].done, text: t[i].text }
    writeTodos(t)
    if (t[i].done) { gainXp(1); cheer() }
  }
  function addTodo(text) {
    text = String(text || "").trim()
    if (!text) return
    var t = todos.slice(); t.push({ done: false, text: text }); writeTodos(t)
  }
  function removeTodo(i) {
    var t = todos.slice(); t.splice(i, 1); writeTodos(t)
  }
  function clearDone() {
    writeTodos(todos.filter(function(x) { return !x.done }))
  }
  readonly property int openTodos: {
    var n = 0
    for (var i = 0; i < todos.length; i++) if (!todos[i].done) n++
    return n
  }
  // Open items first, then done ones; each keeps its index in the file.
  readonly property var todoRows: {
    var open = [], done = []
    for (var i = 0; i < todos.length; i++)
      (todos[i].done ? done : open).push({ index: i, done: todos[i].done, text: todos[i].text })
    return open.concat(done)
  }

  // ------------------------------------------------------------ notes
  function refreshNotes() { if (!notesProc.running) notesProc.running = true }
  Process {
    id: notesProc
    command: ["bash", "-c",
      "cd \"$1\" 2>/dev/null || exit 0; for f in $(ls -t -- *.md 2>/dev/null); do printf '%s\\t%s\\n' \"$f\" \"$(grep -m1 -v '^\\s*$' \"$f\" | sed 's/^#* *//' | cut -c1-60)\"; done",
      "_", root.pdaDir + "/notes"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var out = []
        var lines = String(text || "").split("\n")
        for (var i = 0; i < lines.length; i++) {
          if (!lines[i]) continue
          var p = lines[i].split("\t")
          out.push({ file: p[0], title: p[1] || "(empty note)" })
        }
        root.notes = out
      }
    }
  }
  Timer { interval: 60000; running: true; repeat: true; onTriggered: root.refreshNotes() }

  // Note editor state (same "# Title\n\nbody" format as the cosmo.pda panel).
  property string editingFile: ""
  property bool browsingNotes: false    // "all notes" list on the home screen
  property string noteTitle: ""
  property string noteBody: ""
  property int noteVersion: 0          // bumps when a note is (re)loaded into the editor
  function newNote() {
    var stamp = new Date().toISOString().replace(/[-:]/g, "").replace("T", "-").slice(0, 15)
    noteTitle = ""; noteBody = ""
    editingFile = stamp + ".md"
    noteVersion++
  }
  function openNote(file) {
    noteTitle = ""; noteBody = ""
    editingFile = file
    noteFile.path = pdaDir + "/notes/" + file
    noteFile.reload()
  }
  function saveNote(title, body) {
    if (!editingFile) return
    title = String(title || "").trim(); body = String(body || "").replace(/\s+$/, "")
    if (title === "" && body.trim() === "") return
    noteTitle = title; noteBody = body
    noteFile.path = pdaDir + "/notes/" + editingFile
    noteFile.setText("# " + (title || "Untitled") + "\n\n" + body + "\n")
  }
  function closeNote(title, body) {
    saveNote(title, body)
    editingFile = ""
    noteRefreshTimer.restart()
  }
  function deleteNote(file) {
    if (editingFile === file) editingFile = ""
    rmProc.command = ["rm", "-f", "--", pdaDir + "/notes/" + file]
    rmProc.running = true
    noteRefreshTimer.restart()
  }
  Process { id: rmProc }
  Process { id: mkdirProc; command: ["mkdir", "-p", root.pdaDir + "/notes"]; running: true }
  Timer { id: noteRefreshTimer; interval: 200; onTriggered: root.refreshNotes() }
  FileView {
    id: noteFile
    printErrors: false
    onLoaded: {
      var lines = String(text()).split("\n")
      var i = 0
      while (i < lines.length && lines[i].trim() === "") i++
      root.noteTitle = i < lines.length ? lines[i].replace(/^#+\s*/, "") : ""
      var rest = lines.slice(i + 1)
      while (rest.length && rest[0].trim() === "") rest.shift()
      root.noteBody = rest.join("\n").replace(/\s+$/, "")
      root.noteVersion++
    }
  }

  // ------------------------------------------------------------ battery
  FileView { id: batteryCap; path: "/sys/class/power_supply/battery/capacity"; printErrors: false
    onLoaded: root.battery = parseInt(text()) }
  FileView { id: batteryState; path: "/sys/class/power_supply/battery/status"; printErrors: false
    onLoaded: root.batteryStatus = String(text()).trim() }
  Timer { interval: 30000; running: true; repeat: true
    onTriggered: { batteryCap.reload(); batteryState.reload() } }


  // ------------------------------------------------------------ Pip (companion)
  // State shared by both copies of the view; Companion.qml draws it.
  property string pipSay: ""            // last answer (speech bubble)
  property var pipDid: []               // actions taken for that answer
  property bool pipBusy: false          // waiting for cosmo-ask
  property bool pipAsking: false        // ask field open
  property bool pipListening: false     // ask field focused
  property bool pipPetted: false
  property string pipMoodOverride: ""   // brief mood after an answer / pet / cheer
  property real pipWokeAt: 0            // tapping a sleeping Pip wakes it for 10 min
  property int pipXp: 0

  readonly property int pipLevel: Math.floor(Math.sqrt(pipXp / 2)) + 1
  readonly property int pipLevelProgress: {
    var lo = 2 * Math.pow(pipLevel - 1, 2), hi = 2 * Math.pow(pipLevel, 2)
    return Math.max(0, Math.min(4, Math.floor(5 * (pipXp - lo) / (hi - lo))))
  }

  readonly property var todayEvents: {
    var _ = minuteKey
    var ev = sync && sync.calendar ? (sync.calendar.events || []) : []
    var key = dayKey(now), out = []
    for (var i = 0; i < ev.length; i++) {
      var s = new Date(ev[i].start), e = new Date(ev[i].end)
      if (dayKey(s) === key || (ev[i].allDay && s <= now && now < e)) out.push({ title: ev[i].title, start: s, end: e, allDay: ev[i].allDay })
    }
    return out
  }
  readonly property var pipBirthday: {
    for (var i = 0; i < todayEvents.length; i++)
      if (/^birthday/i.test(todayEvents[i].title)) return todayEvents[i].title.replace(/^birthday:?\s*/i, "")
    return ""
  }
  readonly property bool pipParty: pipBirthday !== ""
  readonly property var pipNext: {
    for (var i = 0; i < todayEvents.length; i++)
      if (!todayEvents[i].allDay && todayEvents[i].start > now) return todayEvents[i]
    return null
  }
  readonly property int pipNextIn: pipNext ? Math.round((pipNext.start - now) / 60000) : -1
  readonly property bool pipLowBattery: battery >= 0 && battery <= 15 && batteryStatus === "Discharging"
  readonly property bool pipAsleep: {
    var h = now.getHours()
    var night = h >= 23 || h < 6
    return night && !pipBusy && !pipAsking && pipSay === "" && (now.getTime() - pipWokeAt) > 600000
  }

  readonly property string pipMood: {
    if (pipBusy) return "thinking"
    if (pipMoodOverride) return pipMoodOverride
    if (pipListening) return "listen"
    if (pipAsleep) return "sleep"
    if (pipLowBattery) return "sad"
    if (pipParty) return "happy"
    if (pipNextIn >= 0 && pipNextIn <= 15) return "surprised"
    return "idle"
  }

  readonly property string pipAmbient: {
    if (pipAsleep) return "Shh… Pip is asleep. Tap to wake."
    if (pipLowBattery) return "Battery at " + battery + "%. Pip is getting hungry."
    if (pipNextIn >= 0 && pipNextIn <= 15) return pipNext.title + " starts in " + pipNextIn + " min!"
    if (pipParty) return "It's " + pipBirthday + "'s birthday!"
    if (pipNext) return "Next: " + pipNext.title + " at " + Qt.formatTime(pipNext.start, "HH:mm")
    if (openTodos > 0) return openTodos + " to-do" + (openTodos > 1 ? "s" : "") + " left. You've got this."
    return "All clear. Tap me to ask anything."
  }

  Timer { id: moodTimer; interval: 4000; onTriggered: root.pipMoodOverride = "" }
  Timer { id: petTimer; interval: 1600; onTriggered: root.pipPetted = false }
  Timer { id: sayTimer; interval: 25000; onTriggered: root.pipSay = "" }
  function setMood(m, ms) { pipMoodOverride = m; moodTimer.interval = ms || 4000; moodTimer.restart() }
  function cheer() { setMood("happy", 2500) }
  function petPip() {
    if (pipAsleep) pipWokeAt = now.getTime()
    pipPetted = true; petTimer.restart(); setMood("happy", 1800)
  }
  onPipAskingChanged: if (pipAsking && pipAsleep) pipWokeAt = now.getTime()

  function askPip(text) {
    text = String(text || "").trim()
    if (!text || pipBusy) return
    pipBusy = true
    pipSay = ""; pipDid = []
    askProc.command = ["cosmo-ask", text]
    askProc.running = true
  }
  Process {
    id: askProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var r = null
        try { r = JSON.parse(String(text || "")) } catch (e) {}
        root.pipBusy = false
        root.pipAsking = false
        if (!r) { root.pipSay = "Hmm, my brain sent something odd."; root.setMood("sad", 5000); sayTimer.restart(); return }
        root.pipSay = r.say || "Done!"
        root.pipDid = r.did || []
        var done = 0
        for (var i = 0; i < root.pipDid.length; i++) if (String(root.pipDid[i]).indexOf("✓") === 0) done++
        if (done) root.gainXp(done)
        root.setMood(r.mood || "happy", 6000)
        sayTimer.restart()
        root.refreshNotes()
      }
    }
  }

  // XP persists in ~/.local/state/cosmo/pip.json
  FileView {
    id: pipFile
    path: root.homeDir + "/.local/state/cosmo/pip.json"
    printErrors: false
    onLoaded: { try { root.pipXp = JSON.parse(text()).xp || 0 } catch (e) {} }
  }
  Process { id: pipDirProc; command: ["mkdir", "-p", root.homeDir + "/.local/state/cosmo"]; running: true }
  function gainXp(n) {
    var before = pipLevel
    pipXp += n
    pipFile.setText(JSON.stringify({ xp: pipXp }) + "\n")
    if (pipLevel > before) setMood("wink", 3000)
  }

  IpcHandler {
    target: "cosmo.home"
    function character(): string { return root.character }
    function toggle(): void { root.shown = !root.shown }
    function show(): void { root.shown = true }
    function hide(): void { root.shown = false }
    function refresh(): void { root.refresh() }
    function newNote(): void { root.shown = true; root.newNote() }
    function notes(): void { root.shown = true; root.browsingNotes = true }
    function ask(text: string): void { root.shown = true; root.askPip(text) }
  }
  onShownChanged: if (shown) { refresh(); refreshCompanion() }

  Component.onCompleted: { refreshNotes() }

  // ------------------------------------------------------------ windows
  Variants {
    model: Quickshell.screens

    Item {
      id: perScreen
      required property var modelData

      PanelWindow {
        screen: perScreen.modelData
        anchors { top: true; bottom: true; left: true; right: true }
        color: Theme.Color.background
        WlrLayershell.namespace: "cosmo-home"
        WlrLayershell.layer: WlrLayer.Bottom
        // OnDemand: typing works after tapping a text field on the desktop copy.
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        exclusionMode: ExclusionMode.Normal

        HomeView { anchors.fill: parent; home: root; overlay: false }
      }

      PanelWindow {
        screen: perScreen.modelData
        visible: root.shown
        anchors { top: true; bottom: true; left: true; right: true }
        color: Theme.Color.background
        WlrLayershell.namespace: "cosmo-home-overlay"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        exclusionMode: ExclusionMode.Normal

        Item {
          anchors.fill: parent
          focus: true
          Keys.onEscapePressed: root.shown = false
          HomeView { anchors.fill: parent; home: root; overlay: true }
        }
      }
    }
  }
}
