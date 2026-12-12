import QtQuick
import Quickshell
import qs.Commons
import qs.Commons as Theme
import qs.Ui

// Bar button: show/hide the Today screen over your apps.
BarWidget {
  id: root
  moduleName: "cosmo.home"

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰋜"
    tooltipText: "Today"
    fontSize: Style.bar.iconFont * 1.4
    opticalSize: Style.bar.iconCanvas * 1.4
    slotSize: Style.bar.iconSlot * 1.3
    onPressed: function(b) { Quickshell.execDetached(["omarchy-shell", "cosmo.home", "toggle"]) }
  }
}
