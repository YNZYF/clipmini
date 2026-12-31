import QtQuick

// One paper-index language for all main, mini and detached task rows.
// Colour is secondary to the native check state and real text/priority.
Rectangle {
    id:paper
    readonly property var localColors:Theme.forWindow(Window.window)
    required property int rowIndex
    property bool done:false
    property bool selected:false
    property bool hovered:false
    radius:2
    color:selected?paper.localColors.highlight:hovered?paper.localColors.hover:
        rowIndex%2===0?paper.localColors.paper:paper.localColors.field
    Rectangle{
        objectName:"taskIndexStrip";x:0;width:3;height:parent.height
        color:paper.done?paper.localColors.success:paper.localColors.glaze
    }
}
