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
    property bool moving:false
    property bool horizontal:false
    property real start:0
    property real delta:0
    signal prepare()
    signal pin()
    signal remove()
    signal first()
    signal second()
    signal sorting(real distance)
    signal sortCanceled()
    signal dropped(real x,real y)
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
        enabled:rail.bodySwipe && rail.visible && !grip.pressed
        target:null
        yAxis.enabled:false
        dragThreshold:10
        onActiveChanged:{
            if(active){rail.start=rail.reveal;timeout.stop()}
            else rail.settle()
        }
        onActiveTranslationChanged:if(active)rail.slide(activeTranslation.x)
    }
    MouseArea{
        id:grip
        objectName:rail.tag+"Grip"
        anchors.right:parent.right
        width:Math.min(22,parent.width);height:parent.height
        preventStealing:true
        cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
        hoverEnabled:true
        ToolTip.visible:containsMouse&&!pressed
        ToolTip.delay:550
        ToolTip.text:rail.grid?"点击操作 · 拖动排序":"左滑或点击操作 · 上下拖动排序"
        property point origin
        onPressed:e=>{origin=Qt.point(e.x,e.y);rail.start=rail.reveal;rail.moving=false;rail.horizontal=false;timeout.stop()}
        onPositionChanged:e=>{
            if(!pressed)return
            let dx=e.x-origin.x,dy=e.y-origin.y
            if(!rail.horizontal&&!rail.moving&&Math.hypot(dx,dy)>6){
                rail.horizontal=!rail.grid&&Math.abs(dx)>Math.abs(dy)&&dx<0
                rail.moving=!rail.horizontal
            }
            if(rail.horizontal)rail.slide(dx)
            if(rail.moving){rail.delta=dy;rail.sorting(dy)}
        }
        onCanceled:{if(rail.moving)rail.sortCanceled();rail.moving=false;rail.horizontal=false;rail.close()}
        onReleased:e=>{
            let p=mapToItem(rail,e.x,e.y),sort=rail.moving
            rail.moving=false
            if(sort){rail.close();rail.dropped(p.x,p.y)}
            else if(rail.horizontal)rail.settle()
            else rail.open()
            rail.horizontal=false
        }
        Text{anchors.centerIn:parent;text:rail.moving?"↕":"⠿";font.pixelSize:14;color:grip.containsMouse?Theme.accent:Theme.secondary;opacity:grip.containsMouse?1:.55}
    }
    Rectangle{
        visible:rail.moving;width:parent.width;height:2;color:Theme.accent;y:rail.delta<0?0:parent.height-2
    }
    Rectangle{
        width:rail.extent;height:Math.min(parent.height,38);anchors.verticalCenter:parent.verticalCenter
        x:parent.width-rail.reveal
        Behavior on x{enabled:!grip.pressed&&!swipe.active;NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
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