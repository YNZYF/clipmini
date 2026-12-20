import QtQuick
import QtQuick.Controls
ComboBox {
    id: control
    implicitHeight:36
    background:Rectangle {
        radius:Theme.radius
        color:control.down?Theme.hover:Theme.button
        border.color:control.visualFocus?Theme.ring:Theme.stroke
    }
    indicator:Text{
        x:control.width-24;anchors.verticalCenter:parent.verticalCenter
        text:"⌄";color:Theme.accent;font.pixelSize:17
        rotation:control.popup.visible?180:0
        Behavior on rotation {enabled:Theme.motion;NumberAnimation{duration:Theme.duration}}
    }
    contentItem:Text{
        text:control.displayText;verticalAlignment:Text.AlignVCenter
        leftPadding:12;rightPadding:26;elide:Text.ElideRight;color:Theme.ink;font.pixelSize:13
    }
}
