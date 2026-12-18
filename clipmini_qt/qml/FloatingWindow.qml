import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: floating
    objectName: "floatingWindow"
    property var mainWindow
    property bool expanded: true
    property var prefs: backend.tools.prefs
    property bool pinned: prefs.pinned
    property var area: backend.tools.screenAt(-99999,0)
    property string edge: prefs.edge
    property bool vertical: edge==="left" || edge==="right"
    property int panelWidth: Math.min(area.w,Math.max(380,prefs.width))
    property int panelHeight: Math.min(area.h,Math.max(510,prefs.height))
    property real progress: expanded?1:0
    property bool dragging: dragTitle.pressed || resize.active
    property bool moving: false
    property real dragX: 0
    property real dragY: 0
    property string previewEdge: ""
    property int pageIndex: Math.max(0,backend.pages.findIndex(p=>p.id===backend.pageId))
    function cycle(by) {
        let pages=backend.pages
        if(!busy && pages.length>1) backend.selectPage(pages[(pageIndex+by+pages.length)%pages.length].id)
    }
    property bool passive: false
    property bool busy: dragging || editor.taskFormOpen || editor.popupOpen || bar.popupOpen || editor.composing
    Behavior on progress { NumberAnimation {duration:215; easing.type:Easing.OutCubic} }
    visible:false
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color:"transparent"
    opacity: Math.max(.8,Math.min(1,prefs.opacity/100))
    width: Math.round(58+(panelWidth-58)*progress)
    height: Math.round(36+(panelHeight-36)*progress)
    x: moving ? dragX : area.x+(vertical ? (edge==="right"?area.w-width:0) : Math.max(0,Math.min(area.w-panelWidth,prefs.offset)))
    y: moving ? dragY : area.y+(vertical ? Math.max(0,Math.min(area.h-panelHeight,prefs.offset)) : edge==="bottom"?area.h-height:0)
    function showPanel() { openPanel(false) }
    function openPanel(quiet) {
        passive=!!quiet
        reveal.stop()
        expanded=true
        show()
        if(!quiet) requestActivate()
    }
    function showMain() {
        if (!backend.flush()) return
        mainWindow.section="workspace"
        mainWindow.restoreMain()
    }
    function collapse() {
        if (pinned || busy || !backend.flush()) return
        expanded=false
    }
    function foldNow() {
        if (backend.flush()) { expanded=false; reveal.stop() }
    }
    onClosing:function(event){event.accepted=false;foldNow()}
    onVisibleChanged:if(!visible) reveal.stop()
    Timer {
        interval:1200; repeat:true; running:floating.visible && !floating.dragging
        onTriggered:{
            let fresh=backend.tools.screenAt(-99999,0)
            if(JSON.stringify(fresh)!==JSON.stringify(floating.area)) floating.area=fresh
        }
    }
    Timer {
        interval: Math.max(400,floating.prefs.hide_ms)
        running: floating.visible && floating.expanded && !floating.pinned && !hover.hovered && !floating.busy && (!floating.active || floating.passive)
        onTriggered:floating.collapse()
    }
    Timer { id:reveal; interval:Math.max(100,floating.prefs.hover_ms); onTriggered:if(tab.containsMouse && floating.visible) floating.openPanel(true) }
    Shortcut {sequence:"Ctrl+Tab";enabled:floating.active;onActivated:floating.cycle(1)}
    Shortcut {sequence:"Ctrl+Shift+Tab";enabled:floating.active;onActivated:floating.cycle(-1)}
    Shortcut { sequence:"Escape"; enabled:floating.active && !floating.busy; onActivated:floating.foldNow() }
    Rectangle {
        anchors.fill:parent; clip:true; color:"transparent"
        Lens { anchors.fill:parent; radius:Math.min(25,parent.height/2) }
        HoverHandler { id:hover }
        TapHandler { onPressedChanged:if(pressed) floating.passive=false }
        MouseArea {
            id:tab; anchors.fill:parent; visible:enabled; enabled:!floating.expanded && floating.progress<.05
            hoverEnabled:true
            onEntered:if(floating.prefs.activation!=="仅点击") reveal.restart()
            onExited:reveal.stop()
            onClicked:floating.showPanel()
            Label { anchors.centerIn:parent; text:backend.kind==="tasks"?"待办":"记录"; font.bold:true; color:"#173959" }
        }
        ColumnLayout {
            x:13; y:13; width:floating.panelWidth-26; height:floating.panelHeight-26
            opacity: Math.max(0,(floating.progress-.55)/.45)
            visible:opacity>0; enabled:floating.expanded
            spacing:8
            RowLayout {
                Layout.fillWidth:true
                Label {
                    text:"⠿  Lenny"; font.bold:true; font.pixelSize:16; color:"#234461"; Layout.fillWidth:true; Layout.preferredHeight:36
                    verticalAlignment:Text.AlignVCenter
                    MouseArea {
                        id:dragTitle
                        anchors.fill:parent
                        cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                        property point origin
                        property var snap
                        onPressed:event=>{
                            origin=Qt.point(event.x,event.y)
                            floating.dragX=floating.x
                            floating.dragY=floating.y
                            snap=null
                        }
                        onPositionChanged:event=>{
                            if(!pressed)return
                            let dx=event.x-origin.x,dy=event.y-origin.y
                            if(!floating.moving && Math.abs(dx)+Math.abs(dy)<4)return
                            let pt=mapToGlobal(event.x,event.y)
                            let a=backend.tools.screenAt(Math.round(pt.x),Math.round(pt.y))
                            let x=pt.x-a.x,y=pt.y-a.y
                            let ds=[x,a.w-x,y,a.h-y]
                            let i=ds.indexOf(Math.min(...ds))
                            floating.dragX=floating.x+dx
                            floating.dragY=floating.y+dy
                            floating.moving=true
                            floating.previewEdge=["左侧","右侧","顶部","底部"][i]
                            snap={area:a,edge:["left","right","top","bottom"][i],offset:Math.round(i<2?floating.dragY-a.y:floating.dragX-a.x)}
                        }
                        onReleased:{
                            if(snap){
                                floating.area=snap.area
                                backend.tools.configure({edge:snap.edge,offset:snap.offset,screen:snap.area.name})
                            }
                            floating.moving=false
                        }
                        onCanceled:floating.moving=false
                    }
                }
                GlassButton { text:floating.pinned?"取消固定":"固定"; accent:floating.pinned; onClicked:backend.tools.configure({pinned:!floating.pinned}) }
                GlassButton {text:"主窗";onClicked:floating.showMain()}
                GlassButton {text:"收起";onClicked:floating.foldNow()}
            }
            PageBar {id:bar;Layout.fillWidth:true}
            Editor {id:editor;compact:true;Layout.fillWidth:true;Layout.fillHeight:true}
            RowLayout {
                Label {text:backend.status;color:"#375878";font.pixelSize:11}
                Item {Layout.fillWidth:true}
                Label {text:backend.syncStatus;color:"#375878";font.pixelSize:11}
                Label {
                    text:"◢"; color:"#547998"; padding:4
                    DragHandler {
                        id:resize;target:null
                        onActiveChanged:if(active) persistentTranslation=Qt.vector2d(0,0); else backend.tools.configure({
                            width:Math.round(Math.max(380,Math.min(floating.area.w,floating.panelWidth+translation.x*(floating.edge==="right"?-1:1)))),
                            height:Math.round(Math.max(510,Math.min(floating.area.h,floating.panelHeight+translation.y*(floating.edge==="bottom"?-1:1))))})
                    }
                }
            }
        }
        Label {anchors.centerIn:parent;visible:floating.moving; text:"松开吸附到"+floating.previewEdge;padding:12;background:Rectangle{radius:15;color:"white"}}
    }
}
