import QtQuick
import qs.Commons
import qs.Commons as Theme

// Shared CODI art. Tap to ask, hold to pet.
Item {
  id: c
  required property var home
  property bool animate: false        // true while this copy is on screen (enables blinking)

  readonly property color fg: Theme.Color.foreground
  readonly property color bg: Theme.Color.background
  readonly property color accent: Theme.Color.accent
  readonly property string font: Style.font.family

  readonly property real parentSpace: Math.max(52, parent.height - 6)
  property bool blinking: false
  readonly property string mood: (blinking && home.pipMood === "idle") ? "blink" : home.pipMood
  readonly property bool orca: home.character === "cosmorca"
  readonly property bool freeToPlay: animate && orca && !home.pipAsking &&
      !home.pipBusy && !home.pipSay && !home.pipPetted && !home.pipLowBattery
  property int frame: 0
  property int playFrame: -1
  property bool diveNext: true
  readonly property bool petting: orca && home.pipPetted
  onPettingChanged: if (petting) frame = 0
  readonly property int cell: petting ? 120 + frame :
      playFrame >= 0 && freeToPlay ? playFrame : scene * 12 + frame
  onFreeToPlayChanged: {
    playFrame = -1
    if (freeToPlay) {
      interlude.interval = 5000 + Math.floor(Math.random() * 4000)
      interlude.restart()
    } else interlude.stop()
  }
  Timer {
    id: interlude
    onTriggered: if (c.freeToPlay) c.playFrame = c.diveNext ? 48 : 96
  }
  readonly property int scene: mood === "blink" || mood === "sleep" || mood === "sad" ? 3 :
      home.pipPetted || mood === "happy" || mood === "wink" ? 2 :
      home.coverCharging || mood === "surprised" ? 1 : 0
  Timer {
    running: c.animate
    repeat: true
    interval: c.playFrame >= 0 ? 84 : c.orca ? 125 : 168
    onTriggered: {
      if (c.playFrame < 0) {
        c.frame = (c.frame + 1) % 12
      } else if (c.playFrame === 95 || c.playFrame === 119) {
        c.playFrame = -1
        c.diveNext = !c.diveNext
        interlude.interval = 10000 + Math.floor(Math.random() * 8000)
        interlude.restart()
      } else c.playFrame++
    }
  }

  // An occasional blink, every 4-9 s, only while visible.
  Timer {
    id: blinkTimer
    running: c.animate && c.playFrame < 0 && c.home.pipMood === "idle"
    repeat: true
    interval: 6000
    onTriggered: { c.blinking = true; unblink.restart(); interval = 4000 + Math.random() * 5000 }
  }
  Timer { id: unblink; interval: 140; onTriggered: c.blinking = false }

  implicitHeight: col.implicitHeight

  Column {
    id: col
    width: parent.width
    spacing: 6

    Row {
      anchors.horizontalCenter: parent.horizontalCenter
      width: bubble.visible ? parent.width : body.width
      spacing: 10

      Item {
        id: body
        width: bubble.visible || c.home.pipAsking ? 52 : Math.floor(Math.min(100, c.width * 0.50, parentSpace))
        height: width
        anchors.verticalCenter: parent.verticalCenter
        Item {
          anchors.fill: parent
          clip: true
          Image {
            source: c.orca ? "cosmorca.png" : "cat.png"
            smooth: false
            width: parent.width * 12
            height: parent.height * (c.orca ? 11 : 4)
            x: -(c.cell % 12) * parent.width
            y: -Math.floor(c.cell / 12) * parent.height
          }
        }
        Text {
          visible: c.home.pipPetted && !c.orca
          text: "♥"
          font.pixelSize: 16
          color: c.accent
        }
        // one quiet glyph: z while asleep, … while thinking
        Text {
          visible: c.home.pipAsleep || c.home.pipBusy
          anchors.right: parent.right
          anchors.top: parent.top
          anchors.topMargin: 4
          text: c.home.pipBusy ? "…" : "z"
          color: Qt.alpha(c.fg, 0.45)
          font.family: c.font
          font.pixelSize: 11
        }

        MouseArea {
          anchors.fill: parent
          pressAndHoldInterval: 500
          property bool held: false
          onPressed: held = false
          onPressAndHold: { held = true; c.home.petPip() }
          onClicked: {
            if (held) return
            c.home.pipAsking = !c.home.pipAsking
            if (c.home.pipAsking) askField.forceActiveFocus()
          }
        }
      }

      // speech bubble, only when there is an answer
      Rectangle {
        id: bubble
        visible: c.home.pipSay !== ""
        anchors.verticalCenter: parent.verticalCenter
        width: c.width - body.width - parent.spacing
        height: Math.min(96, bubbleText.implicitHeight + 14)
        radius: 10
        color: Qt.tint(c.bg, Qt.alpha(c.fg, 0.07))
        border.width: 1
        border.color: Qt.alpha(c.fg, 0.15)
        Flickable {
          anchors.fill: parent
          anchors.margins: 7
          clip: true
          contentHeight: bubbleText.implicitHeight
          boundsBehavior: Flickable.StopAtBounds
          Text {
            id: bubbleText
            width: parent.width
            text: c.home.pipSay + (c.home.pipDid.length ? "\n" + c.home.pipDid.join("\n") : "")
            color: c.fg
            font.family: c.font
            font.pixelSize: 11
            wrapMode: Text.WordWrap
          }
        }
        MouseArea { anchors.fill: parent; onClicked: c.home.pipSay = "" }
      }
    }

    // ask field
    Rectangle {
      visible: c.home.pipAsking
      width: parent.width
      height: 26
      radius: 13
      color: Qt.alpha(c.fg, 0.06)
      border.width: 1
      border.color: askField.activeFocus ? c.accent : Qt.alpha(c.fg, 0.15)
      TextInput {
        id: askField
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        verticalAlignment: TextInput.AlignVCenter
        color: c.fg
        font.family: c.font
        font.pixelSize: 11
        clip: true
        selectByMouse: true
        enabled: !c.home.pipBusy
        onActiveFocusChanged: c.home.pipListening = activeFocus
        onAccepted: { c.home.askPip(text); text = "" }
        Keys.onEscapePressed: { text = ""; c.home.pipAsking = false }
        Text {
          anchors.verticalCenter: parent.verticalCenter
          visible: !askField.text
          text: c.home.pipBusy ? "thinking…" : "Ask… (Fn+Space to talk)"
          color: Qt.alpha(c.fg, 0.45)
          font: askField.font
        }
      }
    }
  }
}
