import QtQuick
import QtQuick.Controls
Switch {
    id:control
    readonly property var localColors:Theme.forWindow(Window.window)
    implicitWidth:54;implicitHeight:32
    indicator:Rectangle{
        id:track;objectName:"elasticSwitchTrack"
        width:48;height:28;radius:14;anchors.centerIn:parent
        color:control.checked?control.localColors.selected:control.localColors.switchOff
        border.width:control.visualFocus?2:1
        border.color:control.visualFocus?control.localColors.ring:control.localColors.stroke
        Behavior on color {enabled:Theme.motion;ColorAnimation{duration:Theme.duration}}
        Rectangle {
            id:thumb;objectName:"elasticSwitchThumb"
            property real travel:control.visualPosition
            property real stretch:Theme.motion?Math.sin(Math.PI*Math.max(0,Math.min(1,travel))):0
            Behavior on travel {enabled:Theme.motion&&!control.down;SpringAnimation{spring:4.2;damping:.29;epsilon:.003}}
            x:3+Math.max(-.025,Math.min(1.025,travel))*(42-width)
            y:(track.height-height)/2
            width:22+(Theme.motion?(control.down?4:0)+11*stretch:0)
            height:22-(Theme.motion?5*stretch:0);radius:height/2
            color:"#fafcff";border.width:1;border.color:"#9be5edf4";antialiasing:true
            Text{
                anchors.centerIn:parent
                text:control.checked?"✓":"−";color:control.checked?control.localColors.selected:"#7890a2"
                font.pixelSize:11;font.bold:true
                opacity:1-thumb.stretch*.75
                scale:Theme.motion?.7+.3*Math.abs(thumb.travel-.5)*2:1
            }
        }
    }
}
