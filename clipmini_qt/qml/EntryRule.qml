import QtQuick
Item {
    anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom
    height:3
    Rectangle{x:3;width:12;height:2;radius:1;color:Theme.accent;opacity:.68}
    Rectangle{anchors.left:parent.left;anchors.leftMargin:22;anchors.right:parent.right;height:1;color:Theme.divider}
}
