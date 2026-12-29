import QtQuick
import QtQuick.Controls
Switch {
    id:control
    implicitWidth:54;implicitHeight:32
    indicator:Rectangle{
        width:48;height:28;radius:14;anchors.centerIn:parent
        color:control.checked?Theme.selected:Theme.switchOff
        border.width:control.visualFocus?2:1
        border.color:control.visualFocus?Theme.ring:Theme.stroke
        Behavior on color {enabled:Theme.motion;ColorAnimation{duration:Theme.duration}}
        Rectangle {
            property real travel:control.visualPosition
            Behavior on travel {enabled:Theme.motion && !control.down;NumberAnimation{duration:Theme.bounce;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve}}
            x:3+Math.max(-.02,Math.min(1.02,travel))*(42-width);y:3
            width:22+(Theme.motion ? (control.down?5:0)+8*Math.sin(Math.PI*Math.max(0,Math.min(1,travel))) : 0);height:22;radius:11;color:"white";scale:control.down?Theme.press:1
            Behavior on scale{enabled:Theme.motion&&!control.down;NumberAnimation{duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve}}

        }
    }
}
