import QtQuick
import QtQuick.Controls
Switch {
    id:control
    implicitWidth:54;implicitHeight:32
    indicator:Rectangle{
        width:48;height:28;radius:14;anchors.centerIn:parent
        color:control.checked?Theme.selected:Theme.switchOff
        Behavior on color {enabled:Theme.motion;ColorAnimation{duration:Theme.duration}}
        Rectangle {
            property real travel:control.visualPosition
            Behavior on travel {enabled:Theme.motion && !control.down;NumberAnimation{duration:Theme.bounce;easing.type:Easing.OutBack;easing.overshoot:Theme.islandSpring}}
            x:3+travel*(42-width);y:3
            width:22+(Theme.motion ? (control.down?5:0)+8*Math.sin(Math.PI*Math.max(0,Math.min(1,travel))) : 0);height:22;radius:11;color:"white"

        }
    }
}
