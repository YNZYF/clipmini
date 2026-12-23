import QtQuick
import QtQuick.Controls

AbstractButton {
    id:control
    property string glyph:""
    property bool selected:false
    property bool danger:false
    property color accent:Theme.accent
    property bool confirmed:false
    function confirm(){confirmed=true;reset.restart()}
    Timer{id:reset;interval:Theme.confirmMs;onTriggered:control.confirmed=false}
    implicitWidth:28;implicitHeight:28;padding:0
    hoverEnabled:true
    Accessible.name:text
    ToolTip.visible:hovered
    ToolTip.delay:450
    ToolTip.text:text
    HoverHandler{cursorShape:Qt.PointingHandCursor}
    contentItem:Item{
        PinGlyph{
            anchors.centerIn:parent
            shape:control.confirmed?"check":control.glyph
            ink:control.confirmed?Theme.success:control.danger&&control.hovered?Theme.warning:control.selected?control.accent:Theme.secondary
            scale:control.down?Theme.checkPress:1
            Behavior on scale{enabled:Theme.motion;NumberAnimation{duration:Theme.feedback;easing.type:Easing.OutBack}}
        }
    }
    background:Rectangle{
        radius:9;antialiasing:true
        color:control.down?Theme.pressed:control.confirmed?Theme.pinButton:control.danger&&control.hovered?Theme.dangerButton:control.selected||control.hovered?Theme.hoverTint:"transparent"
        border.width:control.visualFocus?1:0;border.color:Theme.ring
        Behavior on color{enabled:Theme.motion;ColorAnimation{duration:Theme.feedback}}
    }
}
