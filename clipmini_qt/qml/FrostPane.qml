import QtQuick

// A single rounded layer, with no second rectangular HWND beneath the pane.
Rectangle {
    id:pane
    radius:23
    antialiasing:true
    color:backend.tools.prefs.glass ? Theme.frost : Theme.sheet
    border.color:Theme.stroke
    Rectangle {
        anchors.fill:parent
        anchors.margins:1
        radius:Math.max(0,pane.radius-1)
        antialiasing:true
        gradient:Gradient {
            GradientStop{position:0;color:Theme.dark?"#13ffffff":"#45ffffff"}
            GradientStop{position:.5;color:"transparent"}
            GradientStop{position:1;color:Theme.foot}
        }
    }
}
