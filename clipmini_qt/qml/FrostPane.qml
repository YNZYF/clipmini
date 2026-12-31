import QtQuick

// A single rounded layer, with no second rectangular HWND beneath the pane.
Rectangle {
    id:pane
    readonly property var localColors:Theme.forWindow(Window.window)
    radius:23
    antialiasing:true
    color:backend.tools.prefs.glass ? pane.localColors.frost : pane.localColors.sheet
    border.color:backend.tools.prefs.glass?pane.localColors.stroke:pane.localColors.outline
    Rectangle {
        anchors.fill:parent
        anchors.margins:1
        radius:Math.max(0,pane.radius-1)
        antialiasing:true
        gradient:Gradient {
            GradientStop{position:0;color:backend.tools.prefs.glass?(Theme.dark?"#22ffffff":"#65ffffff"):"transparent"}
            GradientStop{position:.24;color:backend.tools.prefs.glass?(Theme.dark?"#09ffffff":"#21ffffff"):"transparent"}
            GradientStop{position:.68;color:"transparent"}
            GradientStop{position:1;color:backend.tools.prefs.glass?pane.localColors.foot:"transparent"}
        }
    }
}
