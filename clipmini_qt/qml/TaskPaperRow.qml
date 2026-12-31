import QtQuick

// One paper-index language for all main, mini and detached task rows.
// Colour is secondary to the native check state and real text/priority.
Rectangle {
    id:paper
    required property int rowIndex
    property bool done:false
    property bool selected:false
    property bool hovered:false
    radius:2
    color:selected?Theme.highlight:hovered?Theme.hover:
        rowIndex%2===0?Theme.paper:Theme.field
    Rectangle{
        objectName:"taskIndexStrip";x:0;width:3;height:parent.height
        color:paper.done?Theme.success:Theme.glaze
    }
}
