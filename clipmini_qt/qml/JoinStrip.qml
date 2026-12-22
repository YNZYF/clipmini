import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Index-only model avoids recreating the grabbed delegate while neighbours move.
ListView {
    id:strip
    required property var values
    signal reordered(var ordered)
    readonly property int cell:Math.max(104,Math.min(170,Math.floor(width/2.4)))
    property int moving:-1
    property int slotIndex:-1
    property real cursor:0
    property real grab:0
    property int landed:-1
    property real delta:0
    NumberAnimation{id:land;target:strip;property:"delta";to:0;duration:Theme.bounce
        easing.type:Easing.OutBack;easing.overshoot:Theme.spring;onFinished:strip.landed=-1}
    readonly property real leftEdge:Math.max(0,Math.min((count-1)*cell,contentX+cursor-grab))
    onLeftEdgeChanged:if(moving>=0)slotIndex=Math.round(leftEdge/cell)
    model:values.length;orientation:ListView.Horizontal;clip:true
    boundsBehavior:Flickable.StopAtBounds
    visible:count>1;Layout.fillWidth:true;Layout.preferredHeight:48
    interactive:moving<0
    function cancelMove(){moving=-1;slotIndex=-1}
    onValuesChanged:{land.stop();landed=-1;cancelMove()}
    Rectangle{
        parent:strip.contentItem
        visible:strip.moving>=0;z:10
        x:strip.leftEdge+4;y:5;width:strip.cell-8;height:36
        color:Theme.selected;radius:11;scale:Theme.dragLift
        Rectangle{z:-1;anchors.fill:parent;anchors.topMargin:4;anchors.bottomMargin:-4;radius:11;color:"#30243952"}
        Label{anchors.fill:parent;anchors.margins:7;verticalAlignment:Text.AlignVCenter
            text:"⠿ "+(strip.slotIndex+1)+"  "+(strip.values[strip.moving]||"").replace(/\s+/g," ")
            textFormat:Text.PlainText;elide:Text.ElideRight;color:"white";font.pixelSize:13}
    }
    MouseArea{
        parent:strip;anchors.fill:parent;z:12;preventStealing:true
        cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
        onPressed:e=>{
            strip.cancelFlick()
            let i=Math.floor((strip.contentX+e.x)/strip.cell)
            if(i<0 || i>=strip.count){e.accepted=false;return}
            land.stop();strip.landed=-1
            strip.cursor=e.x;strip.grab=strip.contentX+e.x-i*strip.cell
            strip.slotIndex=i;strip.moving=i
        }
        onPositionChanged:e=>{if(pressed && strip.moving>=0)strip.cursor=e.x}
        onCanceled:strip.cancelMove()
        onReleased:{
            if(strip.moving<0)return
            let copy=strip.values.slice(),to=strip.slotIndex
            let offset=strip.leftEdge-to*strip.cell
            copy.splice(to,0,copy.splice(strip.moving,1)[0])
            strip.cancelMove()
            strip.reordered(copy)
            if(Theme.motion){strip.delta=offset;strip.landed=to;land.restart()}
        }
        onWheel:e=>strip.contentX=Math.max(0,Math.min(strip.contentWidth-strip.width,strip.contentX-e.angleDelta.y))
    }
    onVisibleChanged:if(!visible)cancelMove()
    Timer{
        interval:16;repeat:true;running:strip.moving>=0 && (strip.cursor<18 || strip.cursor>strip.width-18)
        onTriggered:strip.contentX=Math.max(0,Math.min(strip.contentWidth-strip.width,strip.contentX+(strip.cursor<18?-7:7)))
    }
    delegate:Item{
        id:part
        required property int index
        width:strip.cell;height:48
        readonly property bool held:strip.moving===index
        readonly property int destination:held?strip.slotIndex:strip.moving<0?index:
            index>strip.moving && index<=strip.slotIndex?index-1:
            index<strip.moving && index>=strip.slotIndex?index+1:index
        z:held?5:1
        Rectangle{
            id:chip;objectName:"joinChip"+part.index
            visible:!part.held
            x:4+(part.destination-part.index)*strip.cell
            transform:Translate{x:strip.landed===part.index?strip.delta:0}
            y:5;height:36;width:part.width-8;radius:11
            color:Theme.button
            scale:strip.landed===part.index?Theme.dragLift:1
            Behavior on x{enabled:Theme.motion && strip.moving>=0 && !part.held;NumberAnimation{duration:Theme.bounce;easing.type:Easing.OutBack;easing.overshoot:Theme.islandSpring}}
            Behavior on scale{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
            Label{anchors.fill:parent;anchors.margins:7;verticalAlignment:Text.AlignVCenter
                text:"⠿ "+(part.destination+1)+"  "+(strip.values[part.index]||"").replace(/\s+/g," ")
                textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.ink;font.pixelSize:13}
        }
    }
}
