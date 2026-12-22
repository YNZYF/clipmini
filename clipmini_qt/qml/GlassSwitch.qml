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
            x:3+control.visualPosition*(42-width);y:3
            width:control.down ? 27 : 22;height:22;radius:11;color:"white"
            Behavior on width {enabled:Theme.motion;NumberAnimation{duration:95;easing.type:Easing.OutCubic}}
            Behavior on x {enabled:Theme.motion && !control.down;NumberAnimation{duration:190;easing.type:Easing.OutBack;easing.overshoot:.85}}
        }
    }
}
