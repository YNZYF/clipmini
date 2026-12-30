import QtQuick
import QtQuick.Controls
import "RingGeometry.js" as Geo

Item{
    id:preview;objectName:"ringLayoutPreview";Accessible.role:Accessible.Pane;Accessible.name:"环形槽位预览"
    required property var slots
    required property int capacity
    required property string caption
    required property int selected
    signal selectSlot(int index)
    signal receiveFunction(int index,string action)
    signal moveSlot(int fromIndex,int toIndex)
    property int dragFrom:-1
    property int dragTo:-1
    property point dragPoint:Qt.point(0,0)
    property bool dragging:false
    activeFocusOnTab:true
    Accessible.description:"方向键选择，Ctrl 加方向键移动扇区，拖动已有扇区以调整排序"
    function cancelMove(){dragging=false;dragFrom=-1;dragTo=-1;paint.requestPaint()}
    function step(delta,reorder){
        const at=Math.max(0,selected),to=Math.max(0,Math.min(reorder?slots.length-1:Math.min(slots.length,capacity-1),at+delta))
        if(reorder&&at<slots.length&&to>=0&&to!==at)moveSlot(at,to)
        else if(!reorder)selectSlot(to)
    }
    Keys.onPressed:e=>{
        if(e.key===Qt.Key_Escape&&dragging){cancelMove();e.accepted=true}
        else if([Qt.Key_Left,Qt.Key_Up,Qt.Key_Right,Qt.Key_Down].includes(e.key)){
            step(e.key===Qt.Key_Left||e.key===Qt.Key_Up?-1:1,!!(e.modifiers&Qt.ControlModifier));e.accepted=true
        }
    }
    onVisibleChanged:if(!visible)cancelMove()
    readonly property real outerRadius:Math.max(40,Math.min(width,height)/2-13)
    readonly property real holeRadius:outerRadius*.42
    readonly property int displayCount:Math.max(1,slots.length)
    readonly property var band:Geo.measure(width,height,outerRadius-2,holeRadius+3)
    function angle(i){return Geo.angle(i,displayCount)}
    function indexAt(x,y){return Geo.primaryIndex(Geo.polar(band,x,y),band,displayCount)}
    function addAt(x,y){
        let p=Geo.polar(band,x,y)
        return slots.length<capacity&&p.r<=holeRadius?slots.length:-1
    }
    function selectAt(x,y){let i=indexAt(x,y),add=addAt(x,y);selectSlot(add>=0?add:i<0?-1:Math.min(i,slots.length))}
    onSlotsChanged:{if(dragging)cancelMove();paint.requestPaint()}
    onCapacityChanged:paint.requestPaint()
    onDisplayCountChanged:paint.requestPaint()
    onSelectedChanged:paint.requestPaint()
    Canvas{
        id:paint;anchors.fill:parent;antialiasing:true
        onPaint:{
            let c=getContext("2d"),x=width/2,y=height/2,n=preview.displayCount,R=preview.outerRadius,H=preview.holeRadius,d=Geo.span(n)
            c.reset()
            let shadow=c.createRadialGradient(x,y,R-4,x,y,R+11)
            shadow.addColorStop(0,Theme.shade);shadow.addColorStop(1,"transparent")
            c.beginPath();c.arc(x,y,R+11,0,Math.PI*2);c.fillStyle=shadow;c.fill()
            c.beginPath();c.arc(x,y,R,0,Math.PI*2);c.fillStyle=Theme.mist;c.fill()
            for(let i=0;i<n;i++){
                let a=preview.angle(i),lo=a-d/2+Geo.gap(d),hi=a+d/2-Geo.gap(d),filled=i<preview.slots.length,hot=preview.dragging?preview.dragTo===i:preview.selected===i
                c.beginPath();c.arc(x,y,preview.band.outer,lo,hi);c.arc(x,y,preview.band.inner,hi,lo,true);c.closePath()
                let g=c.createRadialGradient(x,y,H+3,x,y,R)
                g.addColorStop(0,hot?Theme.button:Theme.sheet)
                g.addColorStop(.65,hot?Theme.highlight:filled?Theme.card:Theme.button)
                g.addColorStop(1,hot?Theme.mist:Theme.ceramicEdge)
                c.fillStyle=g;c.fill()
                c.strokeStyle=hot?Theme.ring:Theme.stroke;c.lineWidth=hot?2:1;c.stroke()
                if(backend.tools.prefs.glass){c.beginPath();c.arc(x,y,R-4,lo+.012,hi-.012);c.strokeStyle=Theme.dark?"#779cd0de":"#d9ffffff";c.lineWidth=1;c.stroke()}
            }
            c.beginPath();c.arc(x,y,H,0,Math.PI*2);c.fillStyle=Theme.sheet;c.fill();c.strokeStyle=Theme.outline;c.lineWidth=1;c.stroke()
        }
        Connections{target:Theme;function onDarkChanged(){paint.requestPaint()}function onToneChanged(){paint.requestPaint()}}
    }
    Repeater{
        model:preview.displayCount
        delegate:Column{
            required property int index
            width:Geo.textWidth(preview.band.mid,Geo.span(preview.displayCount),90);spacing:1
            opacity:preview.dragging&&preview.dragFrom===index?.36:1
            readonly property bool occupied:index<preview.slots.length
            readonly property var slotData:occupied?preview.slots[index]:null
            x:preview.width/2+Math.cos(preview.angle(index))*preview.band.mid-width/2
            y:preview.height/2+Math.sin(preview.angle(index))*preview.band.mid-height/2
            Label{
                width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight
                text:slotData?slotData.label:"＋";font.pixelSize:slotData?(slotData.label.length>6?11:14):20;font.bold:true
                color:preview.selected===index?Theme.accent:occupied?Theme.ink:Theme.hint
            }
            Label{
                width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;font.pixelSize:9;color:Theme.secondary
                text:slotData?(slotData.kind==="group"?"外圈":slotData.kind==="preset"?"预设":""):"添加"
            }
        }
    }
    Column{
        anchors.centerIn:parent;width:preview.holeRadius*1.8;spacing:3
        Label{width:parent.width;text:preview.caption;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;font.pixelSize:13;font.bold:true;color:Theme.ink}
        Label{width:parent.width;text:preview.slots.length+"/"+preview.capacity;horizontalAlignment:Text.AlignHCenter;font.pixelSize:11;color:Theme.accent}
        Label{width:parent.width;text:preview.slots.length<preview.capacity?"＋ 添加":"已满";horizontalAlignment:Text.AlignHCenter;font.pixelSize:9;color:Theme.secondary}
    }
    Rectangle{
        visible:preview.dragging&&preview.dragFrom>=0&&preview.dragFrom<preview.slots.length
        z:6;width:76;height:34;radius:11
        x:preview.dragPoint.x-width/2;y:preview.dragPoint.y-height/2
        color:Theme.selected;border.color:Theme.stroke;scale:Theme.dragLift
        Label{anchors.fill:parent;anchors.margins:4;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
            text:parent.visible?preview.slots[preview.dragFrom].label:"";color:"white";font.bold:true;elide:Text.ElideRight}
    }
    MouseArea{
        anchors.fill:parent;hoverEnabled:true;preventStealing:true
        cursorShape:preview.dragging?Qt.ClosedHandCursor:Qt.PointingHandCursor
        property point origin
        onPressed:e=>{
            preview.forceActiveFocus()
            origin=Qt.point(e.x,e.y);preview.dragFrom=preview.indexAt(e.x,e.y)
            preview.dragging=false;preview.dragTo=-1
        }
        onPositionChanged:e=>{
            if(!pressed||preview.dragFrom<0||preview.dragFrom>=preview.slots.length)return
            if(!preview.dragging&&Math.hypot(e.x-origin.x,e.y-origin.y)<8)return
            preview.dragging=true;preview.dragPoint=Qt.point(e.x,e.y)
            const to=preview.indexAt(e.x,e.y)
            if(preview.dragTo!==to){preview.dragTo=to;paint.requestPaint()}
        }
        onReleased:e=>{
            const from=preview.dragFrom,to=preview.indexAt(e.x,e.y),moving=preview.dragging
            preview.cancelMove()
            if(moving){if(to>=0&&to<preview.slots.length&&from!==to)preview.moveSlot(from,to)}
            else preview.selectAt(e.x,e.y)
        }
        onCanceled:preview.cancelMove()
    }
    DropArea{
        anchors.fill:parent;keys:["qingyan-profile-action"]
        onEntered:drag=>{if(drag.source&&drag.source.actionId)drag.accept(Qt.CopyAction);else drag.accepted=false}
        onPositionChanged:drag=>{
            let i=preview.addAt(drag.x,drag.y)
            if(i<0)i=preview.indexAt(drag.x,drag.y)
            if(i>=0)preview.selectSlot(Math.min(i,preview.slots.length))
        }
        onDropped:drop=>{
            let i=preview.addAt(drop.x,drop.y)
            if(i<0)i=preview.indexAt(drop.x,drop.y)
            if(i>=0&&drop.source&&drop.source.actionId){preview.receiveFunction(Math.min(i,preview.slots.length),drop.source.actionId);drop.accept(Qt.CopyAction)}
            else drop.accepted=false
        }
    }
}
