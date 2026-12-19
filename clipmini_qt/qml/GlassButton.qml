import QtQuick
import QtQuick.Controls

Button {
    id: control
    property bool accent: false
    scale: down ? .96 : 1
    Behavior on scale { enabled:Theme.motion; NumberAnimation { duration:110; easing.type:Easing.OutCubic } }
    implicitHeight: 36
    padding: 10
    font.pixelSize: 13
    contentItem: Text {
        text: control.text
        color: !control.enabled ? Theme.hint : control.accent ? "#ffffff" : Theme.ink
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        font: control.font
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 12
        color: control.accent ? (control.down ? "#2868c4" : Theme.selected) : (control.down ? Theme.pressed : control.hovered ? Theme.hover : Theme.button)
        border.color:control.visualFocus?Theme.ring:Theme.stroke
        border.width:control.visualFocus?2:1
        opacity: control.enabled ? 1 : 0.4
        Behavior on color { enabled:Theme.motion; ColorAnimation { duration: 120 } }
    }
}
