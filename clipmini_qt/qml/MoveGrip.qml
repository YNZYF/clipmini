import QtQuick
import QtQuick.Controls

// Shared row action: the main window keeps its original grip; in mini
// notes the printed ordinal is the actual action target. Never steal text.
Rectangle {
    id:grip
    readonly property var localColors:Theme.forWindow(Window.window)
    required property var rail
    readonly property var board:rail.orderBoard
    property bool permitted:true
    property bool taking:false
    property bool borrowedIndex:false
    property int bookmarkNumber:0
    readonly property bool bookmark:borrowedIndex||bookmarkNumber>0
    property var activateAction:null
    readonly property bool hovered:mouse.containsMouse
    function openAction(){if(activateAction&&activateAction()===false)return;rail.open()}
    implicitWidth:28;implicitHeight:30
    width:implicitWidth;height:implicitHeight
    radius:8;z:24
    visible:permitted&&rail.visible&&(rail.reveal===0||mouse.pressed)
    color:borrowedIndex?"transparent":taking?grip.localColors.highlight:mouse.containsMouse?grip.localColors.hoverTint:"transparent"
    Accessible.role:Accessible.Button
    Accessible.name:bookmarkNumber>0?"第"+bookmarkNumber+"条 · 行操作":"行操作"
    Accessible.description:bookmark?"单击序号打开 · 长按拖动排序 · 方向键排序":"单击展开 · 长按拖动排序 · 左滑展开 · 方向键排序"
    Accessible.onPressAction:if(visible)openAction()
    activeFocusOnTab:visible
    border.width:activeFocus?2:0;border.color:grip.localColors.ring
    function step(delta){
        if(rail.customSort){rail.customSort.step(delta);return}
        if(!board||board.owner||rail.rowIndex<0)return
        let dest=rail.rowIndex+delta
        if(dest>=0&&dest<board.host.count)rail.dropped(dest)
    }
    Keys.onReturnPressed:e=>{openAction();e.accepted=true}
    Keys.onSpacePressed:e=>{openAction();e.accepted=true}
    Keys.onUpPressed:e=>{step(-1);e.accepted=true}
    Keys.onDownPressed:e=>{step(1);e.accepted=true}
    Keys.onEscapePressed:e=>{rail.close();if(taking)rail.cancelSort();taking=false;e.accepted=true}
    ToolTip.visible:mouse.containsMouse&&!mouse.pressed&&!rail.menuOpen
    ToolTip.delay:420
    ToolTip.text:bookmark?"单击序号操作 · 长按拖动排序":"单击展开操作 · 长按拖动排序"
    ActionBadge{
        objectName:"moveGripBadge";anchors.centerIn:parent;kind:!grip.bookmark?"grip":"";visible:!grip.bookmark;width:18;height:18
        opacity:grip.taking||mouse.containsMouse?1:.82
    }
    Loader{
        anchors.fill:parent;active:grip.bookmarkNumber>0&&!grip.borrowedIndex
        sourceComponent:MechanicalIndex{
            width:grip.width;height:grip.height;stamp:true;miniBookmark:true
            value:grip.bookmarkNumber;digitWidth:Math.max(5,Math.min(7,(grip.width-5-(slots-1))/slots));plateHeight:grip.hovered||grip.taking?15:12
            emphasized:grip.hovered||grip.taking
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
                if(Math.hypot(dx,dy)>7){hold.stop();if(grip.bookmark){cancelled=true;return}}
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
            else if(!cancelled&&!longPressed&&containsMouse)grip.openAction()
            clear()
        }
        onCanceled:{if(grip.taking)rail.cancelSort();if(sliding)rail.close();clear()}
    }
}
