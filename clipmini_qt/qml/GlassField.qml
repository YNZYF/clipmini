import QtQuick
import QtQuick.Controls

TextField {
    id: field
    implicitHeight: 39
    leftPadding: 12
    rightPadding: 12
    font.pixelSize: 14
    color: Theme.ink
    placeholderTextColor: Theme.hint
    selectByMouse: true
    background: Rectangle {
        radius: Theme.radius
        color: field.activeFocus ? Theme.focused : Theme.field
        border.width: field.activeFocus ? 1.5 : 1
        border.color: field.activeFocus ? Theme.ring : Theme.outline
        Behavior on border.color {enabled:Theme.motion;ColorAnimation {duration:Theme.duration}}
    }
}
