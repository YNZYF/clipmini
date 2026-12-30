import QtQuick
import QtQuick.Controls

// One six-dot control: click opens, deliberate hold lifts, early left swipe
// opens the same actions. Never take selection or scrolling from card text.
Rectangle {
    id:grip
    required property var rail
    readonly property var board:rail.orderBoard
    property bool permitted:true
    property bool taking:false
    implicitWidth:28;implicitHeight:30
    width:implicitWidth;height:implicitHeight
    radius:8;z:24
    visible:permitted&&rail.visible&&(rail.reveal===0||mouse.pressed)
    color:taking?Theme.highlight:mouse.containsMouse?Theme.hoverTint:"transparent"
    Accessible.role:Accessible.Button
    Accessible.name:"行操作"
    Accessible.description:"单击展开 · 长按拖动排序 · 左滑展开 · 方向键排序"
    Accessible.onPressAction:if(visible)rail.open()
    activeFocusOnTab:visible
    border.width:activeFocus?2:0;border.color:Theme.ring
    function step(delta){
        if(rail.customSort){rail.customSort.step(delta);return}
        if(!board||board.owner||rail.rowIndex<0)return
        let dest=rail.rowIndex+delta
        if(dest>=0&&dest<board.host.count)rail.dropped(dest)
    }
    Keys.onReturnPressed:e=>{rail.open();e.accepted=true}
    Keys.onSpacePressed:e=>{rail.open();e.accepted=true}
    Keys.onUpPressed:e=>{step(-1);e.accepted=true}
    Keys.onDownPressed:e=>{step(1);e.accepted=true}
    Keys.onEscapePressed:e=>{rail.close();if(taking)rail.cancelSort();taking=false;e.accepted=true}
    ToolTip.visible:mouse.containsMouse&&!mouse.pressed
    ToolTip.delay:420
    ToolTip.text:"单击展开操作 · 长按拖动排序"
    Grid{
        anchors.centerIn:parent
        columns:2;rowSpacing:3;columnSpacing:3
        Repeater{model:6
            Rectangle{width:3;height:3;radius:1.5;color:grip.taking||mouse.containsMouse?Theme.accent:Theme.secondary}
        }
    }
    Timer{
        id:hold;interval:340
        onTriggered:{
            if(!mouse.pressed||mouse.sliding||mouse.cancelled)return
            mouse.longPressed=true
            grip.taking=rail.beginSort(mouse.origin)
        }
    }
    MouseArea{
        id:mouse
        anchors.fill:parent;hoverEnabled:true;preventStealing:true
        acceptedButtons:Qt.LeftButton
        cursorShape:grip.taking?Qt.ClosedHandCursor:Qt.PointingHandCursor
        property point origin
        property bool sliding:false
        property bool cancelled:false
        property bool longPressed:false
        function coordinates(e){return mapToItem(null,e.x,e.y)}
        function clear(){hold.stop();rail.handleHeld=false;rail.swiping=false;sliding=false;cancelled=false;longPressed=false;grip.taking=false}
        onPressed:e=>{
            if(grip.board&&grip.board.owner){e.accepted=false;return}
            origin=coordinates(e);sliding=false;cancelled=false;longPressed=false;grip.taking=false
            rail.handleHeld=true;hold.restart()
        }
        onPositionChanged:e=>{
            if(!pressed||cancelled)return
            let p=coordinates(e),dx=p.x-origin.x,dy=p.y-origin.y
            if(grip.taking){rail.dragSort(dx,dy);return}
            if(longPressed)return
            if(!sliding){
                if(Math.hypot(dx,dy)>7)hold.stop()
                if(dx<=-12&&Math.abs(dx)>=1.35*Math.abs(dy)){
                    sliding=true;rail.swiping=true;rail.claim();rail.prepare();rail.start=rail.reveal
                }else{
                    if(Math.abs(dy)>12&&Math.abs(dy)>Math.abs(dx)||dx>12)cancelled=true
                    return
                }
            }
            rail.slide(dx)
        }
        onReleased:e=>{
            hold.stop()
            if(grip.taking){let p=coordinates(e);rail.dragSort(p.x-origin.x,p.y-origin.y);rail.finishSort()}
            else if(sliding){rail.swiping=false;rail.settle()}
            else if(!cancelled&&!longPressed&&containsMouse)rail.open()
            clear()
        }
        onCanceled:{if(grip.taking)rail.cancelSort();if(sliding)rail.close();clear()}
    }
}
