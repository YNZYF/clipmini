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
    Behavior on reveal {enabled:Theme.motion&&!rail.swiping;NumberAnimation{duration:Theme.duration;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
    property bool armed:false
    property bool swiping:false
    property bool handleHeld:false
    property var orderBoard:null
    property int rowIndex:-1
    readonly property bool direct:!!orderBoard&&orderBoard.directRail===rail
    readonly property bool moving:!!orderBoard&&orderBoard.owner===rail
    property real start:0
    property var group:orderBoard
    property var tools:[extra,more].filter(v=>!!v)
    property string caption:""
    property bool canPin:true
    property bool canDelete:true
    signal action(string label)
    readonly property var full:restore?["恢复"]:(canPin?[pinned?"取消置顶":"置顶"]:[]).concat(tools,canDelete?["删除"]:[])
    readonly property int capacity:Math.max(3,Math.min(6,Math.floor((width-12)/54)))
    readonly property var shown:full.length<=capacity?full:full.slice(0,capacity-2).concat(["更多",full[full.length-1]])
    readonly property var overflow:full.slice(capacity-2,full.length-1)
    function claim(){
        if(!group)return
        if(group.activeRail&&group.activeRail!==rail&&typeof group.activeRail.close==="function")group.activeRail.close()
        group.activeRail=rail
    }
    function invoke(label){
        if(label==="更多"){timeout.stop();overflowMenu.open();return}
        if(label==="删除"&&!armed){armed=true;timeout.restart();return}
        close()
        if(label==="删除"||label==="恢复")remove()
        else if(label==="置顶"||label==="取消置顶")pin()
        else if(extra&&label===extra)first()
        else if(more&&label===more)second()
        else action(label)
    }
    signal prepare()
    signal pin()
    signal remove()
    signal first()
    signal second()
    signal dropped(int destination)
    readonly property real extent:Math.min(width,shown.length*54+6)
    z:20
    clip:true
    function close(){reveal=0;armed=false;timeout.stop();if(overflowMenu&&overflowMenu.opened)overflowMenu.close();if(group&&group.activeRail===rail)group.activeRail=null}
    function open(){claim();prepare();reveal=extent;timeout.restart()}
    function slide(dx){if(dx<0)claim();reveal=Math.max(0,Math.min(extent,start-dx))}
    function settle(){if(reveal>Math.min(44,extent*.30))open();else close()}
    onVisibleChanged:if(!visible)close()
    Component.onDestruction:if(group&&group.activeRail===rail)group.activeRail=null
    Timer{id:timeout;interval:5500;onTriggered:rail.close()}
    PointHandler{
        id:hold
        parent:rail.surface
        enabled:!!rail.orderBoard&&rail.visible&&rail.bodySwipe
        acceptedButtons:Qt.LeftButton
        acceptedModifiers:Qt.NoModifier
        onActiveChanged:{
            if(active){
                if(!rail.handleHeld&&!rail.reveal&&!rail.orderBoard.owner){rail.orderBoard.dismiss();delay.restart()}
            }else{
                delay.stop()
                if(rail.moving&&!rail.direct)rail.orderBoard.finish()
            }
        }
        onPointChanged:{
            if(!active)return
            let dx=point.scenePosition.x-point.scenePressPosition.x
            let dy=point.scenePosition.y-point.scenePressPosition.y
            if(Math.hypot(dx,dy)>7)delay.stop()
            if(rail.moving&&!rail.direct)rail.orderBoard.update(dx,dy)
        }
        onCanceled:{delay.stop();if(rail.moving&&!rail.direct)rail.orderBoard.reset()}
    }
    Timer{
        id:delay;interval:340
        onTriggered:if(hold.active&&!rail.handleHeld&&!rail.swiping&&rail.orderBoard&&!rail.orderBoard.owner)rail.orderBoard.begin(rail,rail.orderBoard.host.mapFromItem(rail.surface,hold.point.position.x,hold.point.position.y).y)
    }
    TapHandler{
        parent:rail.surface
        enabled:rail.bodySwipe&&rail.visible
        acceptedButtons:Qt.RightButton
        onTapped:rail.open()
    }
    GlassMenu{
        id:overflowMenu
        x:Math.max(0,rail.width-width);y:rail.height
        onClosed:if(rail.reveal)timeout.restart()
        Repeater{
            model:rail.reveal&&rail.full.length>rail.capacity?rail.overflow:[]
            delegate:GlassMenuItem{
                required property string modelData
                objectName:rail.tag+"Overflow-"+modelData
                text:modelData
                onTriggered:rail.invoke(modelData)
            }
        }
    }
    SheetSurface{
        id:tray;objectName:rail.tag+"Tray"
        width:rail.caption?rail.width:rail.extent
        height:Math.min(parent.height,rail.caption?36:38);anchors.verticalCenter:parent.verticalCenter
        x:parent.width-width+Math.max(0,rail.extent-rail.reveal)
        visible:rail.reveal>0
        radius:Math.min(12,height/3)
        MouseArea{anchors.fill:parent;onClicked:rail.close()}
        Text{
            visible:!!rail.caption
            x:9;anchors.verticalCenter:parent.verticalCenter
            width:Math.max(0,parent.width-rail.extent-16);text:rail.caption;textFormat:Text.PlainText
            elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:13
        }
        Row{
            anchors.right:parent.right;anchors.rightMargin:2;anchors.verticalCenter:parent.verticalCenter
            width:rail.extent-4;height:Math.max(1,parent.height-4);spacing:3
            Repeater{
                id:actions
                model:rail.reveal>0?rail.shown:[]
                delegate:GlassButton{
                    required property string modelData
                    required property int index
                    readonly property bool danger:modelData==="删除"
                    objectName:danger||rail.restore?rail.tag+"Remove":rail.tag+"Action"+index
                    width:(parent.width-3*(actions.count-1))/actions.count;height:parent.height;padding:0
                    accent:(!danger&&index===0)||(danger&&rail.armed);destructive:danger&&!rail.armed
                    text:danger&&rail.armed?"确认删除":modelData
                    font.pixelSize:12
                    Accessible.name:danger&&rail.armed?"确认删除":modelData
                    onClicked:rail.invoke(modelData)
                }
            }
        }
    }
}
