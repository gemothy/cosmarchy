import QtQuick

Item {
  id: phone
  required property color fg
  required property color bg
  required property color accent
  required property string family
  required property var session
  required property bool modemBusy
  required property string companion
  signal back()
  signal action(string name, string digits)
  property string digits: ""
  property bool armed: false
  readonly property string phase: session.phase || "off"
  readonly property bool offline: phase === "off" || phase === "error"
  readonly property bool incoming: phase === "incoming" || phase === "waiting"
  readonly property bool ongoing: incoming || ["dialing","ringing","active","held","ending"].includes(phase)
  readonly property bool editable: !ongoing && phase !== "starting" && phase !== "stopping"
  readonly property bool valid: digits === "*58259" || /^(\+?1)?[2-9][0-9]{2}[2-9][0-9]{6}$/.test(digits)
  readonly property color green: "#9ece6a"
  readonly property color danger: "#f7768e"
  readonly property color dim: Qt.alpha(fg,0.72)
  readonly property real unit: Math.min(width/700,height/360)
  readonly property real gap: 10*unit
  readonly property string title: ({
    off:"Phone offline", starting:"Finding network…", ready:"Ready to dial",
    dialing:"Dialing…", ringing:"Ringing…", incoming:"Incoming call",
    waiting:"Call waiting", active:"Connected", held:"On hold",
    ending:"Hanging up…", ended:"Call ended", failed:"Call failed",
    busy:"Line busy", stopping:"Stopping…", error:"Phone unavailable"
  })[phase] || "Checking…"
  function timeText(sec) {
    return String(Math.floor(sec/60)).padStart(2,"0") + ":" + String(sec%60).padStart(2,"0")
  }
  function enter(t) {
    if (!editable || !visible) return
    armed = false
    if (t === "erase") digits = digits.slice(0,-1)
    else if (/^[0-9*#+]$/.test(t) && digits.length < 12) digits += t
  }
  function primary() {
    if (incoming) { action("answer",""); return }
    if (!editable || modemBusy) return
    if (offline) { action("start",""); return }
    if (!valid) return
    if (armed) { armed=false; action("dial",digits) }
    else armed=true
  }
  onVisibleChanged: if (!visible) { armed=false; if (!ongoing) digits="" }
  onPhaseChanged: {
    armed=false
    if (phase==="incoming" || phase==="waiting" || phase==="ended" || phase==="off") digits=""
  }
  Timer { interval: 7000; running: phone.armed; onTriggered: phone.armed=false }

  component Label: Text {
    font.family: phone.family
    font.pixelSize: 14*phone.unit
    color: phone.fg
    elide: Text.ElideRight
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
  }
  component Key: Rectangle {
    id: keyFace
    property string caption: ""
    property string small: ""
    property color tint: Qt.alpha(phone.fg,.06)
    property color ink: phone.fg
    property real size: 15
    signal tapped()
    radius: 14*phone.unit
    color: hit.pressed ? Qt.lighter(tint,1.4) : tint
    border.width: 1
    border.color: Qt.alpha(phone.fg,.10)
    opacity: enabled ? 1 : .48
    scale: hit.pressed ? .96 : 1
    Behavior on scale { NumberAnimation { duration: 75 } }
    Row {
      anchors.centerIn: parent
      spacing: 9*phone.unit
      Label { text: keyFace.caption; color: keyFace.ink; font.bold: true; font.pixelSize: keyFace.size*phone.unit }
      Label {
        visible: keyFace.small !== ""
        text: keyFace.small
        anchors.verticalCenter: parent.verticalCenter
        color: phone.dim; font.pixelSize: 11*phone.unit; font.letterSpacing: 1
      }
    }
    MouseArea { id: hit; anchors.fill: parent; onClicked: keyFace.tapped() }
  }

  Item {
    id: header
    width: parent.width; height: 42*phone.unit
    Key { width: 85*phone.unit; height: parent.height; caption: "‹ Back"; onTapped: phone.back() }
    Label {
      anchors.left: parent.left; anchors.leftMargin: 104*phone.unit
      height: parent.height
      text: "PHONE"; font.letterSpacing: 2; font.bold: true; color: phone.accent
    }
    Label {
      anchors.right: parent.right
      height: parent.height
      text: "Lucky Mobile  ·  Physical SIM"
      color: phone.dim
    }
  }

  Rectangle {
    id: info
    anchors.top: header.bottom; anchors.topMargin: phone.gap*1.5
    anchors.bottom: parent.bottom
    width: phone.ongoing ? parent.width : Math.floor(parent.width*.49)
    radius: 19*phone.unit
    color: Qt.alpha(phone.accent,.07)
    border.color: Qt.alpha(phone.accent,.22)
    Column {
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.top: parent.top; anchors.topMargin: 12*phone.unit
      spacing: 4*phone.unit
      width: parent.width-24*phone.unit
      Image {
        width: 78*phone.unit; height: width
        anchors.horizontalCenter: parent.horizontalCenter
        source: Qt.resolvedUrl("../cosmo.home/"+(phone.companion==="cat"?"cat":"cosmorca")+".png")
        sourceClipRect: Qt.rect(576,0,192,192)
        smooth: false
      }
      Label {
        width: parent.width
        text: phone.modemBusy && phone.offline ? "Modem in use" : phone.title
        font.bold: true
        color: phone.phase==="failed" || phone.phase==="error" ? phone.danger : phone.accent
        font.pixelSize: 16*phone.unit
      }
      Label {
        width: parent.width
        textFormat: Text.PlainText
        readonly property string caller: phone.incoming ? phone.session.caller || "" : ""
        text: phone.incoming ? (caller==="P" ? "Private number" : caller.replace(/^([+]1)([0-9]{3})([0-9]{3})([0-9]{4})$/, "$1 $2 $3 $4") || "Unknown number") : phone.phase==="active" ? phone.timeText(phone.session.seconds||0) :
              phone.digits || (phone.ongoing ? "Voice call" : "Enter number")
        color: phone.digits || phone.ongoing ? phone.fg : phone.dim
        font.pixelSize: 27*phone.unit; font.bold: true
        fontSizeMode: Text.Fit; minimumPixelSize: 13
      }
      Label {
        width: parent.width
        text: phone.modemBusy && phone.offline ? "Stop data or finish SIM check" :
              phone.incoming ? "Physical SIM" : phone.digits==="*58259" ? "Lucky Mobile self-service" :
              phone.digits && !phone.valid && phone.editable ? "Use a Canadian or US number" :
              phone.session.audio ? "Handset · Mic on" : phone.ongoing ? "Mic off" : "Experimental · no emergency calls"
        font.pixelSize: 12*phone.unit
        color: phone.dim
      }
    }
    Row {
      anchors.bottom: parent.bottom; anchors.bottomMargin: 15*phone.unit
      anchors.horizontalCenter: parent.horizontalCenter
      spacing: phone.gap
      Key {
        visible: phone.incoming || !phone.ongoing
        width: (!phone.offline && !phone.incoming ? 188 : phone.incoming ? 215 : 290)*phone.unit
        height: 55*phone.unit
        caption: phone.incoming ? "󰏲  Answer" : phone.offline ? "󰏲  Start phone" :
                 phone.phase==="starting" ? "Starting…" : phone.armed ? "Confirm call" : "󰏲  Call"
        enabled: phone.incoming || (!phone.modemBusy && phone.editable && (phone.offline || phone.valid))
        tint: phone.green; ink: "#14251e"
        onTapped: phone.primary()
      }
      Key {
        visible: !phone.offline
        width: (phone.ongoing ? 215 : 92)*phone.unit; height: 55*phone.unit
        caption: phone.incoming ? "Decline" : phone.ongoing ? "End call" : "Off"
        tint: phone.ongoing ? phone.danger : Qt.alpha(phone.fg,.09)
        ink: phone.ongoing ? "#311121" : phone.fg
        enabled: phone.phase!=="stopping" && phone.phase!=="ending"
        onTapped: phone.action(phone.ongoing ? "end" : "stop","")
      }
    }
    Label {
      width: parent.width
      anchors.bottom: parent.bottom; anchors.bottomMargin: 82*phone.unit
      text: phone.session.audio ? "Earpiece · Enter end" : phone.ongoing ? "Handset · Experimental" : "No emergency calling"
      color: phone.session.audio ? phone.accent : phone.dim; font.pixelSize: 12*phone.unit
    }
  }
  Grid {
    visible: !phone.ongoing
    anchors.left: info.right; anchors.leftMargin: phone.gap*1.5
    anchors.right: parent.right
    anchors.top: info.top; anchors.bottom: info.bottom
    columns: 3; spacing: phone.gap
    Repeater {
      model: ["1","2","3","4","5","6","7","8","9","*","0","#","Lucky","+","⌫"]
      Key {
        required property int index
        required property string modelData
        width: (parent.width-2*phone.gap)/3
        height: (parent.height-4*phone.gap)/5
        caption: modelData
        small: ["","ABC","DEF","GHI","JKL","MNO","PQRS","TUV","WXYZ"][index]||""
        size: index===12 ? 15 : 22
        enabled: phone.editable
        ink: index>=12 ? phone.accent : phone.fg
        onTapped: {
          if (index===12) { phone.armed=false; phone.digits="*58259" }
          else phone.enter(index===14 ? "erase" : modelData)
        }
      }
    }
  }
}
