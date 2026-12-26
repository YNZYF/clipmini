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
    readonly property bool direct:!!orderBoard&&orderBoard.directRail===rail
    readonly property bool moving:!!orderBoard&&orderBoard.owner===rail
    property real start:0
    property var group:orderBoard
    property var tools:[extra,more].filter(v=>!!v)
    property string caption:""
    property bool canPin:true
    property bool canDelete:true
    signal action(string label)
    readonly property string sectionKey:tag.startsWith("note")?"note":tag.startsWith("task")?"task":tag
    readonly property var full:{
        if(restore)return ["恢复"]
        let normal=(canPin?[pinned?"取消置顶":"置顶"]:[]).concat(tools)
        let preferred=backend.tools.prefs.swipe_actions[sectionKey]||""
        if(preferred&&normal.includes(preferred)){
            normal.splice(normal.indexOf(preferred),1)
            normal.splice(canPin?1:0,0,preferred)
        }
        return normal.concat(canDelete?["删除"]:[])
    }
    readonly property int capacity:Math.max(3,Math.min(4,Math.floor((width-12)/54)))
    readonly property var shown:full.length<=capacity?full:full.slice(0,capacity-2).concat(["更多",full[full.length-1]])
    readonly property var overflow:full.slice(capacity-2,full.length-1)
    function claim(){
        if(!group)return
        if(group.activeRail&&group.activeRail!==rail)group.activeRail.close()
        group.activeRail=rail
    }
    property bool fullMenu:false
    function resetMenu(){if(!overflowMenu.visible)fullMenu=false}
    function context(){
        if(moving)return
        claim();prepare()
        fullMenu=true;timeout.stop()
        overflowMenu.open()
    }
    function invoke(label){
        if(label==="更多"){fullMenu=false;timeout.stop();overflowMenu.open();return}
        if(label==="删除"&&!armed){if(!reveal)open();armed=true;timeout.restart();return}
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
    function close(){reveal=0;armed=false;timeout.stop();if(group&&group.activeRail===rail)group.activeRail=null}
    function open(){resetMenu();claim();prepare();reveal=extent;timeout.restart()}
    function slide(dx){if(dx<0)claim();reveal=Math.max(0,Math.min(extent,start-dx))}
    function settle(){if(reveal>Math.min(44,extent*.30))open();else close()}
    onVisibleChanged:if(!visible){if(overflowMenu)overflowMenu.close();close()}
    Shortcut{sequence:"Escape";enabled:rail.visible&&(rail.moving||rail.reveal>0)&&!overflowMenu.visible
        onActivated:{if(rail.moving)rail.orderBoard.reset();rail.close()}
    }
    Timer{id:timeout;interval:5500;onTriggered:rail.close()}
    DragHandler{
        id:swipe
        parent:rail.surface
        enabled:rail.bodySwipe && rail.visible && !rail.moving
        target:null
        yAxis.enabled:false
        dragThreshold:10
        onActiveChanged:{
            if(active){rail.claim();rail.start=rail.reveal;timeout.stop()}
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
                if(!rail.reveal&&!rail.orderBoard.owner){rail.orderBoard.dismiss();delay.restart()}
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
        onTriggered:if(hold.active&&!rail.swiping&&rail.orderBoard&&!rail.orderBoard.owner)rail.orderBoard.begin(rail,rail.orderBoard.host.mapFromItem(rail.surface,hold.point.position.x,hold.point.position.y).y)
    }
    TapHandler{
        parent:rail.surface
        enabled:rail.bodySwipe&&rail.visible
        acceptedButtons:Qt.RightButton
        onTapped:rail.context()
    }
    GlassMenu{
        id:overflowMenu
        x:Math.max(0,rail.width-width);y:rail.height
        height:Math.min(implicitHeight,rail.Window.window?rail.Window.window.height-24:360)
        onClosed:{if(rail.reveal)timeout.restart();else if(rail.group&&rail.group.activeRail===rail)rail.group.activeRail=null}
        Repeater{
            model:rail.fullMenu?rail.full:(rail.reveal&&rail.full.length>rail.capacity?rail.overflow:[])
            delegate:GlassMenuItem{
                required property string modelData
                text:modelData
                implicitHeight:31
                onTriggered:rail.invoke(modelData)
            }
        }
    }
    Rectangle{
        id:tray;objectName:rail.tag+"Tray"
        width:rail.caption?rail.width:rail.extent
        height:Math.min(parent.height,rail.caption?36:38);anchors.verticalCenter:parent.verticalCenter
        x:parent.width-width+Math.max(0,rail.extent-rail.reveal)
        visible:rail.reveal>0
        color:Theme.dark?"#202e40":"#f1f5fb";radius:Math.min(10,height/3)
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
                delegate:Button{
                    required property string modelData
                    required property int index
                    readonly property bool danger:modelData==="删除"
                    objectName:danger||rail.restore?rail.tag+"Remove":rail.tag+"Action"+index
                    width:(parent.width-3*(actions.count-1))/actions.count;height:parent.height;padding:0
                    Accessible.name:danger&&rail.armed?"确认删除":modelData
                    background:Rectangle{
                        radius:Math.min(8,height/3)
                        color:parent.danger?(rail.armed?"#ba3344":Theme.dark?"#542e3a":"#ffe1e4"):index===0?Theme.selected:Theme.dark?"#36485f":"#dfe8f6"
                        opacity:parent.down ? .72 : parent.hovered ? .88 : 1
                    }
                    contentItem:Text{
                        text:danger&&rail.armed?"确认删除":modelData
                        color:danger?(rail.armed?"white":Theme.dark?"#ffb4bc":"#a72637"):index===0?"white":Theme.ink
                        font.pixelSize:12;minimumPixelSize:8;fontSizeMode:Text.Fit
                        horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                    }
                    onClicked:rail.invoke(modelData)
                }
            }
        }
    }
}
