import QtQuick
import QtQuick.Controls
CheckBox{
    id:control
    readonly property var localColors:Theme.forWindow(Window.window)
    padding:4;spacing:7
    indicator:Rectangle{
        implicitWidth:19;implicitHeight:19;radius:6
        x:control.leftPadding;y:(control.height-height)/2
        border.width:control.visualFocus?2:1
        border.color:control.checked || control.hovered?control.localColors.selected:control.localColors.hint
        color:control.checked?control.localColors.selected:control.localColors.button
        Behavior on color {enabled:Theme.motion; ColorAnimation{duration:Theme.duration}}
        scale:control.down ? Theme.checkPress : 1
        Behavior on scale {enabled:Theme.motion && !control.down;NumberAnimation{duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve}}
        TickStroke{anchors.fill:parent;marked:control.checked}
    }
    contentItem:Text{
        leftPadding:control.indicator.width+(control.text?control.spacing:0)
        text:control.text;textFormat:Text.PlainText;color:control.localColors.ink;font:control.font
        verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight
    }
    opacity:enabled?1:.55
}
