import QtQuick
import QtQuick.Controls
CheckBox{
    id:control
    padding:4;spacing:7
    indicator:Rectangle{
        implicitWidth:19;implicitHeight:19;radius:6
        x:control.leftPadding;y:(control.height-height)/2
        border.width:control.visualFocus?2:1
        border.color:control.checked || control.hovered?Theme.selected:Theme.hint
        color:control.checked?Theme.selected:Theme.button
        Behavior on color {enabled:Theme.motion; ColorAnimation{duration:100}}
        scale:control.down && Theme.motion ? .89 : 1
        Behavior on scale {enabled:Theme.motion;NumberAnimation{duration:135;easing.type:Easing.OutCubic}}
        Text{
            anchors.centerIn:parent;color:"white";text:"✓";font.bold:true
            scale:control.checked ? 1 : 0
            Behavior on scale {enabled:Theme.motion;NumberAnimation{duration:175;easing.type:Easing.OutBack}}
        }
    }
    contentItem:Text{
        leftPadding:control.indicator.width+(control.text?control.spacing:0)
        text:control.text;textFormat:Text.PlainText;color:Theme.ink;font:control.font
        verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight
    }
    opacity:enabled?1:.55
}
