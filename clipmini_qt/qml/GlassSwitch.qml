import QtQuick
import QtQuick.Controls
Switch {
    id:control
    implicitWidth:54;implicitHeight:32
    indicator:Rectangle{
        width:48;height:28;radius:14;anchors.centerIn:parent
        color:control.checked?"#198963":"#899bae"
        Behavior on color {enabled:Theme.motion;ColorAnimation{duration:145}}
        Rectangle {
            x:3+control.visualPosition*20;y:3;width:22;height:22;radius:11;color:"white"
            Behavior on x {enabled:Theme.motion;NumberAnimation{duration:150;easing.type:Easing.OutCubic}}
        }
    }
}
