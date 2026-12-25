import QtQuick
import QtQuick.Controls

Item {
    id:rail
    property Item surface:parent
    property bool bodySwipe:true
    property bool grid:false
    property bool pinned:false
    property bool restore:false
    property string extra:""
    property string more:""
    property string tag:""
    property real reveal:0
    property bool armed:false
    readonly property bool swiping:swipe.active
    property var orderBoard:null
    property int rowIndex:-1
    readonly property bool moving:!!orderBoard&&orderBoard.owner===rail
    property real start:0
    property real delta:0
    signal prepare()
    signal pin()
    signal remove()
    signal first()
    signal second()
    signal dropped(int destination)
    readonly property real extent:Math.min(width,(restore?1:2+(extra?1:0)+(more?1:0))*57+6)
    z:20
    clip:true
    function close(){reveal=0;armed=false;timeout.stop()}
    function open(){prepare();reveal=extent;timeout.restart()}
    function slide(dx){reveal=Math.max(0,Math.min(extent,start-dx))}
    function settle(){if(reveal>extent*.32)open();else close()}
    onVisibleChanged:if(!visible)close()
    Timer{id:timeout;interval:5500;onTriggered:rail.close()}
    DragHandler{
        id:swipe
        parent:rail.surface
        enabled:rail.bodySwipe && rail.visible && !rail.moving
        target:null
        yAxis.enabled:false
        dragThreshold:10
        onActiveChanged:{
            if(active){rail.start=rail.reveal;timeout.stop()}
            else rail.settle()
        }
        onActiveTranslationChanged:if(active)rail.slide(activeTranslation.x)
    }
    PointHandler{
        id:hold
        parent:rail.surface
        enabled:!!rail.orderBoard&&rail.visible&&rail.bodySwipe
        acceptedButtons:Qt.LeftButton
        acceptedModifiers:Qt.NoModifier
        onActiveChanged:{
            if(active){
                if(!rail.reveal&&!rail.orderBoard.owner)delay.restart()
            }else{
                delay.stop()
                if(rail.moving)rail.orderBoard.finish()
            }
        }
        onPointChanged:{
            if(!active)return
            let dx=point.scenePosition.x-point.scenePressPosition.x
            let dy=point.scenePosition.y-point.scenePressPosition.y
            if(Math.hypot(dx,dy)>7)delay.stop()
            if(rail.moving)rail.orderBoard.update(dx,dy)
        }
        onCanceled:{delay.stop();if(rail.moving)rail.orderBoard.reset()}
    }
    Timer{
        id:delay;interval:340
        onTriggered:if(hold.active&&!rail.swiping&&rail.orderBoard)rail.orderBoard.begin(rail)
    }
    Rectangle{
        width:rail.extent;height:Math.min(parent.height,38);anchors.verticalCenter:parent.verticalCenter
        x:parent.width-rail.reveal
        Behavior on x{enabled:!swipe.active;NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
        visible:x<parent.width
        radius:10;color:Theme.sheet
        Row{
            anchors.fill:parent;anchors.margins:2;spacing:2
            Repeater{
                model:rail.restore?["恢复"]:[rail.pinned?"取消置顶":"置顶",rail.extra,rail.more,"删除"].filter(v=>!!v)
                delegate:Button{
                    required property string modelData
                    required property int index
                    readonly property bool last:index===actions.count-1
                    objectName:last?rail.tag+"Remove":rail.tag+"Action"+index
                    width:(parent.width-2*(actions.count-1))/actions.count;height:parent.height;padding:0
                    background:Rectangle{radius:8;color:last&&!rail.restore?"#bd4149":index===0?"#2368aa":"#465e73";opacity:parent.down ? .8 : 1}
                    contentItem:Text{text:last&&rail.armed?"确认删除":modelData;color:"white";font.pixelSize:12;minimumPixelSize:8;fontSizeMode:Text.Fit;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter}
                    onClicked:{
                        if(last&&!rail.restore&&!rail.armed){rail.armed=true;timeout.restart();return}
                        rail.close()
                        if(last)rail.remove()
                        else if(index===0)rail.pin()
                        else if(index===1)rail.first()
                        else rail.second()
                    }
                }
                id:actions
            }
        }
    }
}