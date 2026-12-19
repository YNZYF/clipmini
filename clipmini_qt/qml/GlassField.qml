import QtQuick
import QtQuick.Controls

TextField {
    id: field
    implicitHeight: 39
    leftPadding: 12
    rightPadding: 12
    font.pixelSize: 14
    color: "#20364d"
    placeholderTextColor: "#6c8197"
    selectByMouse: true
    background: Rectangle {
        radius: 12
        color: field.activeFocus ? "#fcffffff" : "#edf3fb"
        border.width: field.activeFocus ? 1.5 : 1
        border.color: field.activeFocus ? "#4d8deb" : "#dae5f2"
        Behavior on border.color {ColorAnimation {duration:120}}
    }
}
