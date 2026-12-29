import QtQuick
import QtQuick.Controls

// Only this deliberately small affordance accepts the horizontal reveal gesture.
Rectangle {
    id:grip
    required property var rail
    property bool permitted:true
    implicitWidth:26;implicitHeight:28
    width:implicitWidth;height:implicitHeight
    radius:8;z:25
    visible:permitted&&rail.visible&&(rail.reveal===0||mouse.pressed)
    color:mouse.pressed?Theme.highlight:mouse.containsMouse?Theme.hoverTint:Theme.button
    border.color:activeFocus||mouse.containsMouse||mouse.pressed?Theme.ring:Theme.stroke
    border.width:activeFocus?2:1
    Accessible.role:Accessible.Button
    Accessible.name:"行操作"
    Accessible.onPressAction:if(visible)rail.open()
    activeFocusOnTab:visible
    Keys.onReturnPressed:e=>{rail.open();e.accepted=true}
    Keys.onSpacePressed:e=>{rail.open();e.accepted=true}
    Keys.onEscapePressed:e=>{rail.close();e.accepted=true}
    ToolTip.visible:mouse.containsMouse&&!mouse.pressed
    ToolTip.delay:420
    ToolTip.text:"按住向左滑 · 点击操作"
    Label{anchors.centerIn:parent;text:"···";font.pixelSize:19;font.bold:true;color:mouse.pressed||mouse.containsMouse?Theme.accent:Theme.secondary}
    MouseArea {
        id:mouse;anchors.fill:parent;hoverEnabled:true;preventStealing:true
        acceptedButtons:Qt.LeftButton
        cursorShape:pressed?Qt.ClosedHandCursor:Qt.PointingHandCursor
        property point origin
        property bool sliding:false
        property bool cancelled:false
        function clear(){rail.handleHeld=false;rail.swiping=false;sliding=false;cancelled=false}
        onPressed:e=>{
            origin=mapToItem(null,e.x,e.y);sliding=false;cancelled=false
            rail.handleHeld=true
        }
        onPositionChanged:e=>{
            if(!pressed||cancelled)return
            let p=mapToItem(null,e.x,e.y),dx=p.x-origin.x,dy=p.y-origin.y
            if(!sliding){
                if(Math.abs(dy)>12&&Math.abs(dy)>Math.abs(dx)||dx>12){cancelled=true;return}
                if(dx>-12||Math.abs(dx)<1.35*Math.abs(dy))return
                sliding=true;rail.swiping=true;rail.claim();rail.prepare();rail.start=rail.reveal
            }
            rail.slide(dx)
        }
        onReleased:e=>{
            if(sliding){rail.swiping=false;rail.settle()}
            else if(!cancelled)rail.open()
            clear()
        }
        onCanceled:{if(sliding)rail.close();clear()}
    }
}
