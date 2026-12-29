import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id:grip
    required property var rail
    readonly property var board:rail.orderBoard
    property bool taking:false
    implicitWidth:28;implicitHeight:30
    radius:8;z:24
    visible:rail.visible&&rail.reveal===0
    color:taking?Theme.hoverTint:mouse.containsMouse?Theme.mist:"transparent"
    Accessible.role:Accessible.Button
    Accessible.name:"拖动排序"
    Accessible.description:"聚焦后按上、下方向键移动，Esc取消"
    activeFocusOnTab:visible
    border.width:activeFocus?2:0;border.color:Theme.ring
    function step(delta){
        if(!board||board.owner||rail.rowIndex<0)return
        let dest=rail.rowIndex+delta
        if(dest>=0&&dest<board.host.count)rail.dropped(dest)
    }
    Keys.onUpPressed:e=>{step(-1);e.accepted=true}
    Keys.onDownPressed:e=>{step(1);e.accepted=true}
    Keys.onEscapePressed:e=>{if(board&&board.owner===rail){board.cancel();taking=false;e.accepted=true}}
    ToolTip.visible:mouse.containsMouse&&!mouse.pressed
    ToolTip.delay:420
    ToolTip.text:"按住拖动排序"
    Grid{
        anchors.centerIn:parent
        columns:2;spacing:2
        Repeater{model:6
            Rectangle{width:3;height:3;radius:1.5;color:grip.taking||mouse.containsMouse?Theme.accent:Theme.secondary}
        }
    }
    MouseArea{
        id:mouse
        anchors.fill:parent;hoverEnabled:true;preventStealing:true
        cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
        property point origin
        function updateDrag(e){
            if(!grip.board||grip.board.owner!==grip.rail)return
            let p=mapToItem(grip.board.host,e.x,e.y)
            grip.board.update(p.x-origin.x,p.y-origin.y)
        }
        onPressed:e=>{
            if(!grip.board||grip.board.owner){e.accepted=false;return}
            origin=mapToItem(grip.board.host,e.x,e.y)
            // Keep the existing editor focus on mouse press; keyboard access
            // remains available through Tab without stealing typed text.
            grip.board.begin(grip.rail,origin.y,true)
            grip.taking=grip.board.owner===grip.rail
        }
        onPositionChanged:e=>{if(pressed&&grip.taking)updateDrag(e)}
        onReleased:e=>{
            if(!grip.taking)return
            grip.taking=false
            if(grip.board&&grip.board.owner===grip.rail){
                updateDrag(e)
                if(grip.board.targetIndex===grip.board.source&&Math.abs(grip.board.dy)+Math.abs(grip.board.dx)<4)grip.board.reset()
                else grip.board.finish()
            }
        }
        onCanceled:{
            if(grip.taking&&grip.board&&grip.board.owner===grip.rail)grip.board.reset()
            grip.taking=false
        }
    }
}