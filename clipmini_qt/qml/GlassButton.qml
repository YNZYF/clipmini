import QtQuick
import QtQuick.Controls

Button {
    id: control
    property bool accent: false
    scale: down ? .96 : 1
    Behavior on scale { NumberAnimation { duration:110; easing.type:Easing.OutCubic } }
    implicitHeight: 36
    padding: 10
    font.pixelSize: 13
    contentItem: Text {
        text: control.text
        color: !control.enabled ? "#637890" : control.accent ? "#ffffff" : "#29435f"
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        font: control.font
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 12
        color: control.accent ? (control.down ? "#2868c4" : "#397bdf") : (control.down ? "#b9cee3" : control.hovered ? "#edffffff" : "#aaffffff")
        border.color: "#aaffffff"
        opacity: control.enabled ? 1 : 0.4
        Behavior on color { ColorAnimation { duration: 120 } }
    }
}
