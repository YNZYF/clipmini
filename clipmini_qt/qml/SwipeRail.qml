import QtQuick
import QtQuick.Controls

Item {
    id:rail
    readonly property var localColors:Theme.forWindow(Window.window)
    property Item surface:parent
    property bool bodySwipe:true // right-click context only; no body drag
    property bool bookmarkMenu:false
    property var bookmarkPopup:null
    readonly property bool menuOpen:!!bookmarkPopup&&bookmarkPopup.visible
    property var customSort:null
    property bool grid:false
    property bool pinned:false
    property bool restore:false
    property string extra:""
    property string more:""
    property string tag:""
    property real progress:0
    readonly property real reveal:width*progress
    Behavior on progress {enabled:Theme.motion&&!rail.swiping;NumberAnimation{duration:Theme.duration;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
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
    readonly property int capacity:Math.max(2,Math.min(6,Math.floor((width-38)/54)))
    readonly property var shown:full.length<=capacity?full:full.slice(0,capacity-2).concat(["更多",full[full.length-1]])
    readonly property var overflow:full.slice(capacity-2,full.length-1)
    function claim(){
        if(!group)return
        if(group.activeRail&&group.activeRail!==rail&&typeof group.activeRail.close==="function")group.activeRail.close()
        group.activeRail=rail
    }
    // Closed rows have no action surface/menu in the scene graph. Build it
    // on first actual interaction and keep it for this delegate's lifetime.
    // Dynamic items stay parented to the original rail, preserving geometry.
    property var overflowMenu:null
    property var trayItem:null
    function ensureTray(){if(!trayItem)trayItem=trayFactory.createObject(rail)}
    onProgressChanged:if(progress>0)ensureTray()
    function invoke(label){
        if(label==="更多"){
            timeout.stop()
            if(!overflowMenu)overflowMenu=menuFactory.createObject(rail)
            if(overflowMenu)overflowMenu.open()
            return
        }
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
    readonly property real extent:width
    readonly property real openFraction:Math.max(0,Math.min(1,progress))
    readonly property real actionWidth:Math.min(Math.max(0,width-38),shown.length*54+6)
    function beginSort(scene){
        if(customSort)return customSort.begin(scene)
        if(!orderBoard||orderBoard.owner)return false
        const at=orderBoard.host.mapFromItem(null,scene.x,scene.y)
        orderBoard.begin(rail,at.y,true)
        return orderBoard.owner===rail
    }
    function dragSort(dx,dy){if(customSort){customSort.update(dx,dy);return};if(orderBoard&&orderBoard.owner===rail)orderBoard.update(dx,dy)}
    function finishSort(){
        if(customSort){customSort.finish();return}
        if(!orderBoard||orderBoard.owner!==rail)return
        if(orderBoard.targetIndex===orderBoard.source&&Math.abs(orderBoard.dy)+Math.abs(orderBoard.dx)<4)orderBoard.reset()
        else orderBoard.finish()
    }
    function cancelSort(){if(customSort){customSort.cancel();return};if(orderBoard&&orderBoard.owner===rail)orderBoard.reset()}

    z:20
    clip:true
    function close(){progress=0;armed=false;timeout.stop();if(bookmarkPopup&&bookmarkPopup.visible)bookmarkPopup.close();if(overflowMenu&&overflowMenu.opened)overflowMenu.close();if(group&&group.activeRail===rail)group.activeRail=null}
    function open(){
        claim();prepare()
        if(bookmarkMenu){
            if(!bookmarkPopup)bookmarkPopup=bookmarkFactory.createObject(rail)
            if(bookmarkPopup)bookmarkPopup.open()
            return
        }
        ensureTray();progress=1;timeout.restart()
    }
    function slide(dx){if(dx<0){claim();ensureTray()}progress=Math.max(0,Math.min(1,(start-dx)/Math.max(1,extent)))}
    function settle(){if(reveal>Math.min(44,extent*.30))open();else close()}
    onVisibleChanged:if(!visible)close()
    Component.onDestruction:if(group&&group.activeRail===rail)group.activeRail=null
    Timer{id:timeout;interval:5500;onTriggered:rail.close()}
    TapHandler{
        parent:rail.surface
        enabled:rail.bodySwipe&&rail.visible
        acceptedButtons:Qt.RightButton
        onTapped:if(rail.reveal>0)rail.close();else rail.open()
    }
    Component{
        id:bookmarkFactory
        GlassMenu{
            objectName:rail.tag+"BookmarkMenu"
            popupType:Popup.Item
            implicitWidth:Math.min(180,rail.width-12)
            x:Math.max(0,rail.width-width-4);y:Math.max(0,rail.height/2)
            height:Math.min(implicitHeight,Math.max(100,rail.Window.height-16))
            onClosed:{rail.armed=false;if(rail.group&&rail.group.activeRail===rail)rail.group.activeRail=null}
            Repeater{
                model:rail.full.filter(v=>v!=="删除").concat(rail.customSort?["向上移动","向下移动"]:[])
                delegate:GlassMenuItem{
                    required property string modelData
                    objectName:rail.tag+"Bookmark-"+modelData
                    implicitHeight:30;text:modelData
                    onTriggered:{
                        if(modelData==="向上移动"||modelData==="向下移动"){
                            rail.close();rail.customSort.step(modelData==="向上移动"?-1:1)
                        }else rail.invoke(modelData)
                    }
                }
            }
            GlassMenu{
                objectName:rail.tag+"BookmarkDeleteMenu";title:"删除";popupType:Popup.Item
                enabled:rail.canDelete&&!rail.restore
                GlassMenuItem{
                    objectName:rail.tag+"BookmarkConfirmDelete"
                    text:"确认删除";implicitHeight:32
                    onTriggered:{rail.armed=true;rail.invoke("删除")}
                }
            }
        }
    }
    Component{
        id:menuFactory
        GlassMenu{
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
    }
    Component{
        id:trayFactory
        SheetSurface{
        id:tray;objectName:rail.tag+"Tray"
        Accessible.role:Accessible.Pane;Accessible.name:"行操作面板"
        width:rail.width;height:rail.height
        x:Math.max(0,rail.width-rail.reveal);y:0
        visible:rail.reveal>0
        radius:Math.min(rail.surface&&rail.surface.radius!==undefined?rail.surface.radius:12,height/2)
        MouseArea{anchors.fill:parent;onClicked:rail.close()}
        Text{
            visible:!!rail.caption&&width>=66
            x:9;anchors.verticalCenter:parent.verticalCenter
            width:Math.max(0,parent.width-displays.width-38-16);text:rail.caption;textFormat:Text.PlainText
            elide:Text.ElideRight;color:rail.localColors.secondary;font.pixelSize:13
        }
        Row{
            id:displays
            anchors.right:closer.left;anchors.rightMargin:4;anchors.verticalCenter:parent.verticalCenter
            width:rail.caption&&parent.width>=rail.actionWidth+110?rail.actionWidth:Math.max(1,parent.width-38)
            height:Math.max(1,Math.min(34,parent.height-4));spacing:3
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
                    font.pixelSize:width<42?10:12
                    Accessible.name:danger&&rail.armed?"确认删除":modelData
                    onClicked:rail.invoke(modelData)
                }
            }
        }
        GlassButton{
            id:closer;objectName:rail.tag+"Close"
            anchors.right:parent.right;anchors.rightMargin:3;anchors.verticalCenter:parent.verticalCenter
            width:28;height:Math.max(1,Math.min(30,parent.height-4));quiet:true;padding:0
            text:"×";font.pixelSize:18;Accessible.name:"收起操作"
            onClicked:rail.close()
        }
        }
    }
}
