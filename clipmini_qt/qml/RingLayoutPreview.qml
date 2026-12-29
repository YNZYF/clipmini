import QtQuick
import QtQuick.Controls

Item{
    id:preview;objectName:"ringLayoutPreview";Accessible.role:Accessible.Pane;Accessible.name:"环形槽位预览"
    required property var slots
    required property int capacity
    required property string caption
    required property int selected
    signal selectSlot(int index)
    signal receiveFunction(int index,string action)
    readonly property real outerRadius:Math.max(40,Math.min(width,height)/2-13)
    readonly property real holeRadius:outerRadius*.35
    function angle(i){return -Math.PI/2+i*2*Math.PI/capacity}
    function indexAt(x,y){
        let dx=x-width/2,dy=y-height/2,d=Math.hypot(dx,dy)
        if(d<holeRadius||d>outerRadius+7)return -1
        return Math.floor(((Math.atan2(dy,dx)+Math.PI/2+2*Math.PI+Math.PI/capacity)%(Math.PI*2))/(Math.PI*2/capacity))
    }
    function selectAt(x,y){let i=indexAt(x,y);selectSlot(i<0?-1:Math.min(i,slots.length))}
    onSlotsChanged:paint.requestPaint()
    onCapacityChanged:paint.requestPaint()
    onSelectedChanged:paint.requestPaint()
    Canvas{
        id:paint;anchors.fill:parent;antialiasing:true
        onPaint:{
            let c=getContext("2d"),x=width/2,y=height/2,n=preview.capacity,R=preview.outerRadius,H=preview.holeRadius,d=Math.PI*2/n
            c.reset()
            let shadow=c.createRadialGradient(x,y,R-4,x,y,R+11)
            shadow.addColorStop(0,Theme.shade);shadow.addColorStop(1,"transparent")
            c.beginPath();c.arc(x,y,R+11,0,Math.PI*2);c.fillStyle=shadow;c.fill()
            c.beginPath();c.arc(x,y,R,0,Math.PI*2);c.fillStyle=Theme.mist;c.fill()
            for(let i=0;i<n;i++){
                let a=preview.angle(i),lo=a-d/2+.035,hi=a+d/2-.035,filled=i<preview.slots.length,hot=preview.selected===i
                c.beginPath();c.arc(x,y,R-2,lo,hi);c.arc(x,y,H+4,hi,lo,true);c.closePath()
                c.fillStyle=hot?Theme.highlight:filled?Theme.card:Theme.button;c.fill()
                c.strokeStyle=hot?Theme.ring:Theme.stroke;c.lineWidth=hot?2:1;c.stroke()
            }
            c.beginPath();c.arc(x,y,H,0,Math.PI*2);c.fillStyle=Theme.sheet;c.fill();c.strokeStyle=Theme.outline;c.lineWidth=1;c.stroke()
        }
        Connections{target:Theme;function onDarkChanged(){paint.requestPaint()}function onToneChanged(){paint.requestPaint()}}
    }
    Repeater{
        model:preview.capacity
        delegate:Column{
            required property int index
            width:Math.max(47,preview.outerRadius*.64);spacing:1
            readonly property bool occupied:index<preview.slots.length
            readonly property var slotData:occupied?preview.slots[index]:null
            x:preview.width/2+Math.cos(preview.angle(index))*preview.outerRadius*.68-width/2
            y:preview.height/2+Math.sin(preview.angle(index))*preview.outerRadius*.68-height/2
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
        Label{width:parent.width;text:"选择槽位";horizontalAlignment:Text.AlignHCenter;font.pixelSize:9;color:Theme.secondary}
    }
    MouseArea{
        anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
        onClicked:e=>preview.selectAt(e.x,e.y)
    }
    DropArea{
        anchors.fill:parent;keys:["qingyan-profile-action"]
        onEntered:drag=>{if(drag.source&&drag.source.actionId)drag.accept(Qt.CopyAction);else drag.accepted=false}
        onPositionChanged:drag=>{
            let i=preview.indexAt(drag.x,drag.y)
            if(i>=0)preview.selectSlot(Math.min(i,preview.slots.length))
        }
        onDropped:drop=>{
            let i=preview.indexAt(drop.x,drop.y)
            if(i>=0&&drop.source&&drop.source.actionId){preview.receiveFunction(Math.min(i,preview.slots.length),drop.source.actionId);drop.accept(Qt.CopyAction)}
            else drop.accepted=false
        }
    }
}
