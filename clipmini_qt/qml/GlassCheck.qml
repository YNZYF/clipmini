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
        color:control.checked?Theme.selected:"transparent"
        Text{anchors.centerIn:parent;color:"white";text:control.checked?"✓":"";font.bold:true}
    }
    contentItem:Text{
        leftPadding:control.indicator.width+(control.text?control.spacing:0)
        text:control.text;textFormat:Text.PlainText;color:Theme.ink;font:control.font
        verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight
    }
    opacity:enabled?1:.55
}
