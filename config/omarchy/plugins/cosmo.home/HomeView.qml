import QtQuick
import QtQuick.Layouts
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Theme

// Three-column Today screen, laid out for the Cosmo's 864x432 landscape panel:
//   clock / weather / battery  |  7-day agenda  |  to-do + recent notes
Item {
  id: v
  required property var home
  property bool overlay: false

  readonly property color fg: Theme.Color.foreground
  readonly property color accent: Theme.Color.accent
  readonly property color muted: Qt.alpha(Theme.Color.foreground, 0.72)
  readonly property color line: Qt.alpha(Theme.Color.foreground, 0.12)
  readonly property color cardBg: Qt.alpha(Theme.Color.foreground, 0.04)
  readonly property string font: Style.font.family
  readonly property int gap: 10
  readonly property int radius: Math.max(10, Style.cornerRadius || 0)

  readonly property int fBody: 13
  readonly property int fSmall: 11
  readonly property int fLabel: 11

  function weatherIcon(code) {
    var c = Number(code)
    if (c === 113) return "󰖙"
    if (c === 116) return "󰖕"
    if (c === 119 || c === 122) return "󰖐"
    if ([143, 248, 260].indexOf(c) !== -1) return "󰖑"
    if ([200, 386, 389, 392, 395].indexOf(c) !== -1) return "󰖓"
    if ([179, 227, 230, 323, 326, 329, 332, 335, 338, 368, 371].indexOf(c) !== -1) return "󰖘"
    if ([182, 185, 281, 284, 311, 314, 317, 320, 350, 362, 365, 374, 377].indexOf(c) !== -1) return "󰙿"
    return "󰖗"
  }
  function batteryIcon(p, charging) {
    if (charging) return "󰂄"
    if (p >= 90) return "󰁹"
    var icons = ["󰂎", "󰁺", "󰁻", "󰁼", "󰁽", "󰁾", "󰁿", "󰂀", "󰂁", "󰂂"]
    return icons[Math.max(0, Math.min(9, Math.floor(p / 10)))]
  }

  component Card: Rectangle {
    color: v.cardBg
    radius: v.radius
    border.width: 1
    border.color: v.line
  }
  component Label: Text {
    color: v.fg
    font.family: v.font
    font.pixelSize: v.fBody
    elide: Text.ElideRight
  }
  component Header: RowLayout {
    property string title
    property string aside: ""
    spacing: 6
    Text {
      text: parent.title.toUpperCase()
      color: v.accent
      font.family: v.font
      font.pixelSize: v.fLabel
      font.bold: true
      font.letterSpacing: 1.5
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: v.line }
    Text {
      visible: parent.aside !== ""
      text: parent.aside
      color: v.muted
      font.family: v.font
      font.pixelSize: v.fLabel
    }
  }

  RowLayout {
    anchors.fill: parent
    anchors.margins: v.gap
    spacing: v.gap

    // ---------------------------------------------------------- clock
    Card {
      Layout.preferredWidth: Math.round(parent.width * 0.29)
      Layout.fillHeight: true

      ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 0

        Label {
          text: Qt.formatTime(v.home.now, "HH:mm")
          font.pixelSize: 52
          font.weight: Font.DemiBold
          font.letterSpacing: -2
          Layout.alignment: Qt.AlignHCenter
          Layout.topMargin: -4
        }
        Label {
          text: Qt.formatDate(v.home.now, "dddd")
          color: v.accent
          font.pixelSize: 16
          font.bold: true
          Layout.alignment: Qt.AlignHCenter
        }
        Label {
          text: Qt.formatDate(v.home.now, "d MMMM yyyy")
          color: v.muted
          Layout.topMargin: 2
          Layout.fillWidth: true
          horizontalAlignment: Text.AlignHCenter
        }

        // Keep the sky still and leave the interaction area clear for replies.
        Item {
          Layout.fillWidth: true
          Layout.fillHeight: true
          Item {
            anchors.fill: parent
            visible: !v.home.pipAsking && !v.home.pipSay
            Repeater {
              model: [[0.07,0.46,3],[0.22,0.19,2],[0.13,0.71,1],
                      [0.78,0.31,1],[0.91,0.56,3],[0.84,0.77,2],
                      [0.03,0.28,1],[0.94,0.19,2],[0.24,0.61,1]]
              delegate: Item {
                required property var modelData
                x: Math.round(modelData[0]*parent.width)
                y: Math.round(modelData[1]*parent.height)
                readonly property int r: modelData[2]
                opacity: 0.24 + r * 0.15
                Rectangle { x: -parent.r; width: 2*parent.r+1; height: 1; color: v.accent }
                Rectangle { y: -parent.r; height: 2*parent.r+1; width: 1; color: v.accent }
              }
            }
          }
          Companion {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            home: v.home
            animate: v.overlay ? v.home.shown : (ToplevelManager.activeToplevel === null && !v.home.shown)
          }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: v.line; Layout.bottomMargin: 10 }

        // weather
        RowLayout {
          Layout.fillWidth: true
          spacing: 10
          visible: !!(v.home.sync && v.home.sync.weather)
          readonly property var w: v.home.sync && v.home.sync.weather ? v.home.sync.weather : ({})
          Label { text: v.weatherIcon(parent.w.code); font.pixelSize: 28; color: v.accent }
          ColumnLayout {
            spacing: 0
            Layout.fillWidth: true
            Label { text: parent.parent.w.tempC + "°  " + (parent.parent.w.desc || ""); Layout.fillWidth: true }
            Label {
              text: "↑" + parent.parent.w.maxC + "°  ↓" + parent.parent.w.minC + "°  " + (parent.parent.w.area || "")
              color: v.muted; font.pixelSize: v.fSmall; Layout.fillWidth: true
            }
          }
        }

        // Battery level is readable both as a percentage and as a bar.
        RowLayout {
          Layout.fillWidth: true
          Layout.topMargin: 10
          spacing: 10
          visible: v.home.battery >= 0
          readonly property bool charging: v.home.batteryStatus === "Charging" || v.home.batteryStatus === "Full"
          Label {
            text: v.batteryIcon(v.home.battery, parent.charging)
            font.pixelSize: 24
            Layout.preferredWidth: 28
            horizontalAlignment: Text.AlignHCenter
            color: v.home.battery <= 15 && !parent.charging ? Theme.Color.urgent : v.accent
          }
          Label {
            text: v.home.batteryStatus === "Discharging" ? "On battery" : v.home.batteryStatus
            color: v.muted
            Layout.fillWidth: true
          }
          Label { text: v.home.battery + "%"; font.bold: true }
        }
        Rectangle {
          visible: v.home.battery >= 0
          Layout.fillWidth: true
          Layout.topMargin: 4
          height: 4
          radius: 2
          color: v.line
          Rectangle {
            width: parent.width * Math.max(0, Math.min(100, v.home.battery)) / 100
            height: parent.height
            radius: parent.radius
            color: v.home.pipLowBattery ? Theme.Color.urgent : v.accent
          }
        }
      }
    }

    // ---------------------------------------------------------- agenda
    Card {
      Layout.fillWidth: true
      Layout.fillHeight: true

      ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 6

        Header { title: "Agenda"; aside: v.home.syncedText; Layout.fillWidth: true }

        Flickable {
          Layout.fillWidth: true
          Layout.fillHeight: true
          clip: true
          contentHeight: agenda.implicitHeight
          boundsBehavior: Flickable.StopAtBounds

          Column {
            id: agenda
            width: parent.width
            spacing: 2

            Repeater {
              model: v.home.agendaRows
              delegate: Item {
                required property var modelData
                width: agenda.width
                height: modelData.kind === "day" ? (modelData.first ? 22 : 30)
                      : modelData.kind === "event" ? (modelData.where ? 38 : 24)
                      : modelData.text ? Math.max(22, warnText.implicitHeight + 6) : 0

                // day header
                Row {
                  visible: modelData.kind === "day"
                  anchors.bottom: parent.bottom
                  anchors.bottomMargin: 4
                  spacing: 8
                  Label { text: modelData.text || ""; font.bold: true; color: v.fg }
                  Label { text: modelData.sub || ""; color: v.muted; font.pixelSize: v.fSmall }
                }

                // event
                Item {
                  visible: modelData.kind === "event"
                  anchors.fill: parent
                  opacity: modelData.past ? 0.45 : 1
                  Label {
                    id: timeText
                    width: 50
                    text: modelData.time || ""
                    color: modelData.now ? v.accent : v.muted
                    font.pixelSize: v.fSmall
                    y: 3
                  }
                  Rectangle {
                    x: 54; y: 3
                    width: 3; height: parent.height - 6
                    radius: 1.5
                    color: v.accent
                    opacity: modelData.now ? 1 : 0.6
                  }
                  Column {
                    x: 64
                    width: parent.width - 64
                    Label { width: parent.width; text: modelData.title || ""; font.bold: !!modelData.now }
                    Label { width: parent.width; visible: !!modelData.where; text: modelData.where || ""; color: v.muted; font.pixelSize: v.fSmall }
                  }
                }

                // notice / warning
                Text {
                  id: warnText
                  visible: modelData.kind === "note" || modelData.kind === "warn"
                  width: parent.width
                  y: 3
                  text: modelData.text || ""
                  color: modelData.kind === "warn" ? Theme.Color.urgent : v.muted
                  font.family: v.font
                  font.pixelSize: v.fSmall
                  font.italic: modelData.kind === "note"
                  wrapMode: Text.WordWrap
                }
              }
            }
          }
        }
      }
    }

    // ---------------------------------------------------------- to-do + notes
    Card {
      Layout.preferredWidth: Math.round(parent.width * 0.30)
      Layout.fillHeight: true

      ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 6

        Header {
          title: "To-do"
          aside: v.home.openTodos > 0 ? v.home.openTodos + " open" : ""
          Layout.fillWidth: true
        }

        Flickable {
          Layout.fillWidth: true
          Layout.fillHeight: true
          clip: true
          contentHeight: todoCol.implicitHeight
          boundsBehavior: Flickable.StopAtBounds

          Column {
            id: todoCol
            width: parent.width

            Repeater {
              model: v.home.todoRows
              delegate: Item {
                required property var modelData
                width: todoCol.width
                height: 32

                Rectangle {
                  id: box
                  width: 17; height: 17
                  anchors.verticalCenter: parent.verticalCenter
                  radius: 3
                  color: modelData.done ? v.accent : "transparent"
                  border.width: 1.5
                  border.color: modelData.done ? v.accent : v.muted
                  Text {
                    anchors.centerIn: parent
                    visible: modelData.done
                    text: "✓"
                    color: Theme.Color.background
                    font.pixelSize: 11
                    font.bold: true
                  }
                }
                Label {
                  anchors.left: box.right
                  anchors.leftMargin: 9
                  anchors.right: parent.right
                  anchors.verticalCenter: parent.verticalCenter
                  text: modelData.text
                  color: modelData.done ? v.muted : v.fg
                  font.strikeout: modelData.done
                }
                // tap = check/uncheck; hold (or right-click) = delete
                MouseArea {
                  anchors.fill: parent
                  acceptedButtons: Qt.LeftButton | Qt.RightButton
                  pressAndHoldInterval: 600
                  property bool held: false
                  onPressed: held = false
                  onPressAndHold: { held = true; v.home.removeTodo(modelData.index) }
                  onClicked: function(m) {
                    if (held) return
                    if (m.button === Qt.RightButton) v.home.removeTodo(modelData.index)
                    else v.home.toggleTodo(modelData.index)
                  }
                }
              }
            }

            Label {
              visible: v.home.todos.length === 0
              text: "All clear"
              color: v.muted
              font.italic: true
              font.pixelSize: v.fSmall
              height: 24
              verticalAlignment: Text.AlignVCenter
            }
          }
        }

        // add a to-do
        RowLayout {
          Layout.fillWidth: true
          spacing: 8
          Rectangle {
            Layout.fillWidth: true
            height: 26
            radius: v.radius
            color: "transparent"
            border.width: 1
            border.color: todoInput.activeFocus ? v.accent : v.line
            TextInput {
              id: todoInput
              anchors.fill: parent
              anchors.leftMargin: 8
              anchors.rightMargin: 8
              verticalAlignment: TextInput.AlignVCenter
              color: v.fg
              font.family: v.font
              font.pixelSize: v.fSmall + 1
              clip: true
              selectByMouse: true
              onAccepted: { v.home.addTodo(text); text = "" }
              Keys.onEscapePressed: { text = ""; focus = false }
              Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: !todoInput.text && !todoInput.activeFocus
                text: "+ add a to-do"
                color: v.accent
                font.family: v.font
                font.pixelSize: v.fSmall + 1
              }
            }
          }
          Label {
            visible: v.home.openTodos < v.home.todos.length
            text: "clear done"
            color: v.muted
            font.pixelSize: v.fSmall
            MouseArea { anchors.fill: parent; anchors.margins: -6; onClicked: v.home.clearDone() }
          }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: v.line; Layout.topMargin: 2 }

        RowLayout {
          Layout.fillWidth: true
          Layout.topMargin: 2
          Header { title: "Notes"; Layout.fillWidth: true }
          // Only the newest 3 fit here (fixed height, so notes never squeeze
          // the to-do list); "all" opens the full list.
          Label {
            visible: v.home.notes.length > 3
            text: "all " + v.home.notes.length
            color: v.muted
            font.pixelSize: v.fSmall
            Layout.rightMargin: 10
            MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: v.home.browsingNotes = true }
          }
          Label {
            text: "+ new"
            color: v.accent
            font.pixelSize: v.fSmall
            MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: v.home.newNote() }
          }
        }

        Column {
          Layout.fillWidth: true
          Repeater {
            model: v.home.notes.slice(0, 3)
            delegate: Item {
              required property var modelData
              width: parent.width
              height: 24
              Label {
                anchors.fill: parent
                verticalAlignment: Text.AlignVCenter
                text: "󰎚  " + modelData.title
                font.pixelSize: v.fSmall + 1
              }
              // tap = open; hold (or right-click) = delete
              MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                pressAndHoldInterval: 600
                property bool held: false
                onPressed: held = false
                onPressAndHold: { held = true; v.home.deleteNote(modelData.file) }
                onClicked: function(m) {
                  if (held) return
                  if (m.button === Qt.RightButton) v.home.deleteNote(modelData.file)
                  else v.home.openNote(modelData.file)
                }
              }
            }
          }
          Label {
            visible: v.home.notes.length === 0
            text: "No notes yet"
            color: v.muted
            font.italic: true
            font.pixelSize: v.fSmall
          }
        }
      }
    }
  }

  // ---------------------------------------------------------- all notes
  // Same footprint as the editor; opening a note from here returns here.
  Rectangle {
    id: browser
    visible: v.home.browsingNotes && v.home.editingFile === ""
    x: Math.round((v.width - 2 * v.gap) * 0.29) + 2 * v.gap
    y: v.gap
    width: v.width - x - v.gap
    height: v.height - 2 * v.gap
    color: v.overlay ? Theme.Color.background : Qt.alpha(Theme.Color.background, 0.94)
    radius: v.radius
    border.width: 1
    border.color: v.accent

    function stamp(file) {
      var m = String(file).match(/^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})/)
      if (!m) return ""
      var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]))
      return Qt.formatDateTime(d, "d MMM, HH:mm")
    }

    ColumnLayout {
      anchors.fill: parent
      anchors.margins: 12
      spacing: 8

      RowLayout {
        Layout.fillWidth: true
        spacing: 14
        Header { title: "All notes"; aside: String(v.home.notes.length); Layout.fillWidth: true }
        Label {
          text: "+ new"
          color: v.accent
          font.pixelSize: v.fSmall
          MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: v.home.newNote() }
        }
        Label {
          text: "close"
          color: v.accent
          font.bold: true
          MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: v.home.browsingNotes = false }
        }
      }

      Rectangle { Layout.fillWidth: true; height: 1; color: v.line }

      ListView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: v.home.notes
        delegate: Item {
          required property var modelData
          width: ListView.view.width
          height: 32
          Label {
            anchors.left: parent.left
            anchors.right: when.left
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            text: "󰎚  " + modelData.title
          }
          Label {
            id: when
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            text: browser.stamp(modelData.file)
            color: v.muted
            font.pixelSize: v.fSmall
          }
          Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: v.line }
          // tap = open; hold (or right-click) = delete
          MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            pressAndHoldInterval: 600
            property bool held: false
            onPressed: held = false
            onPressAndHold: { held = true; v.home.deleteNote(modelData.file) }
            onClicked: function(m) {
              if (held) return
              if (m.button === Qt.RightButton) v.home.deleteNote(modelData.file)
              else v.home.openNote(modelData.file)
            }
          }
        }
      }

      Label {
        text: "Tap a note to open it, hold to delete."
        color: v.muted
        font.pixelSize: v.fLabel
      }
    }
  }

  // ---------------------------------------------------------- note editor
  // Covers the agenda and to-do columns while a note is open; the clock stays.
  Rectangle {
    id: editorCard
    visible: v.home.editingFile !== ""
    x: Math.round((v.width - 2 * v.gap) * 0.29) + 2 * v.gap
    y: v.gap
    width: v.width - x - v.gap
    height: v.height - 2 * v.gap
    color: v.overlay ? Theme.Color.background : Qt.alpha(Theme.Color.background, 0.94)
    radius: v.radius
    border.width: 1
    border.color: v.accent

    function load() {
      titleField.text = v.home.noteTitle
      bodyField.text = v.home.noteBody
      if (v.home.noteTitle === "") titleField.forceActiveFocus(); else bodyField.forceActiveFocus()
    }
    Connections {
      target: v.home
      function onNoteVersionChanged() { if (editorCard.visible) editorCard.load() }
    }
    onVisibleChanged: if (visible) load()
    Timer { id: autosave; interval: 1000; onTriggered: v.home.saveNote(titleField.text, bodyField.text) }

    ColumnLayout {
      anchors.fill: parent
      anchors.margins: 12
      spacing: 8

      RowLayout {
        Layout.fillWidth: true
        spacing: 14
        TextInput {
          id: titleField
          Layout.fillWidth: true
          color: v.fg
          font.family: v.font
          font.pixelSize: 16
          font.bold: true
          clip: true
          selectByMouse: true
          onTextEdited: autosave.restart()
          Keys.onReturnPressed: bodyField.forceActiveFocus()
          // Tab / Shift+Tab move between title and body instead of typing a tab.
          Keys.onTabPressed: bodyField.forceActiveFocus()
          Keys.onBacktabPressed: bodyField.forceActiveFocus()
          Text {
            visible: !titleField.text
            text: "Title"
            color: v.muted
            font: titleField.font
          }
        }
        Label {
          text: "delete"
          color: Theme.Color.urgent
          font.pixelSize: v.fSmall
          MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: { autosave.stop(); v.home.deleteNote(v.home.editingFile) } }
        }
        Label {
          text: "done"
          color: v.accent
          font.bold: true
          MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: { autosave.stop(); v.home.closeNote(titleField.text, bodyField.text) } }
        }
      }

      Rectangle { Layout.fillWidth: true; height: 1; color: v.line }

      Flickable {
        id: bodyFlick
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        contentHeight: bodyField.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        TextEdit {
          id: bodyField
          width: bodyFlick.width
          color: v.fg
          font.family: v.font
          font.pixelSize: v.fBody
          wrapMode: TextEdit.Wrap
          selectByMouse: true
          onTextChanged: if (activeFocus) autosave.restart()
          Keys.onEscapePressed: { autosave.stop(); v.home.closeNote(titleField.text, bodyField.text) }
          Keys.onTabPressed: titleField.forceActiveFocus()
          Keys.onBacktabPressed: titleField.forceActiveFocus()
          Text {
            visible: !bodyField.text
            text: "Write something…"
            color: v.muted
            font: bodyField.font
          }
        }
      }
    }
  }
}
