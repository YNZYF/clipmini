import QtQuick
import QtQuick.Controls

TextField {
    id: field
    readonly property var localColors:Theme.forWindow(Window.window)
    implicitHeight: 39
    leftPadding: 12
    rightPadding: 12
    font.pixelSize: 14
    color: field.localColors.ink
    placeholderTextColor: field.localColors.hint
    selectByMouse: true
    background: Rectangle {
        radius: Theme.radius
        color: field.activeFocus ? field.localColors.focused : field.localColors.field
        border.width: field.activeFocus ? 1.5 : 1
        border.color: field.activeFocus ? field.localColors.ring : field.localColors.outline
        Behavior on border.color {enabled:Theme.motion;ColorAnimation {duration:Theme.duration}}
    }
}
