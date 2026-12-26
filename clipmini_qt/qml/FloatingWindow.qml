import QtQuick.Effects
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    palette.window: Theme.sheet
    palette.windowText: Theme.ink
    palette.text: Theme.ink
    palette.base: Theme.field
    palette.button: Theme.sheet
    palette.buttonText: Theme.ink
    palette.placeholderText: Theme.hint
    palette.highlight: Theme.selected
    palette.highlightedText: "white"
    palette.light: Theme.stroke
    palette.mid: Theme.hint
    id: floating
    objectName: "floatingWindow"
    transientParent:null
    property var mainWindow
    property bool expanded: true
    property var prefs: backend.tools.prefs
    // A temporary scale mirrors the settings slider until the preference is saved.
    property real dockScalePreview: 0
    readonly property real dockScale: dockScalePreview>0 ? dockScalePreview : prefs.dock_size/100
    readonly property int dockWidth: Math.round(58*dockScale)
    readonly property int dockHeight: Math.round(36*dockScale)
    readonly property bool textTab: prefs.dock_face === "text"
    property int displayMode:[0,1,2].includes(prefs.display_mode)?prefs.display_mode:0
    readonly property bool focusMode:displayMode===2
    readonly property bool mini:!floatClock.visible && displayMode===1 && !editor.taskFormOpen && !editor.popupOpen && !aiQuick.visible && !bell.opened
    readonly property bool quickMode:displayMode===1
    readonly property bool reshaping:morph.running
    WindowCorners{id:cornerMask;host:floating;radius:expanded?Theme.miniCorner:Math.round(dockHeight/2);animating:floating.reshaping}
    property bool pinned: prefs.pinned || focusMode
    function setMode(n){
        if(editor.composing || !backend.tools.saveMode(n))return false
        if(morph.running)settle()
        displayMode=n
        focusDelay.restart()
        return true
    }
    property var area: backend.tools.screenAt(-99999,0)
    property string edge: area.edge
    property bool vertical: edge==="left" || edge==="right"
    property bool free:false
    property real freeX:0
    property real freeY:0
    property int panelWidth:resize.active?resize.previewW:mini?Math.min(area.w,Math.max(330,prefs.mini_width)):area.width
    property int panelHeight:resize.active?resize.previewH:mini?Math.min(area.h,Math.max(245,prefs.mini_height)):area.height
    function anchor(){free=false;reposition()}
    // Preserve the floating position until the tab lands, including a reversal.
    function dock(){
        if(free && (quickMode || !Theme.motion || !visible))anchor()
        expanded=false
    }
    function isFree(s){
        let a=s.area
        let gaps=[s.x-a.x,a.x+a.w-s.x-panelWidth,s.y-a.y,a.y+a.h-s.y-panelHeight]
        let i=gaps.indexOf(Math.min(...gaps))
        if(gaps[i]>(quickMode?0:28))return true
        s.edge=["left","right","top","bottom"][i]
        s.offset=i<2?s.y-a.y:s.x-a.x
        s.label=["左侧","右侧","顶部","底部"][i]
        return false
    }
    function floatAt(s){
        area=Object.assign({},area,s.area)
        freeX=s.x;freeY=s.y;free=true
    }
    property real progress: 1
    property bool dragging: dragTitle.pressed || resize.active
    property bool moving: false

    property string previewEdge: ""
    property int pageIndex: Math.max(0,backend.tools.spacePages.findIndex(p=>p.id===backend.pageId))
    property var recentPages:({})
    Finder{id:miniFinder;host:floating}
    Shortcut{sequence:"Ctrl+G";enabled:floating.expanded;onActivated:miniFinder.show()}
    function saveData(){return miniDesk.save()}
    function prepareFind(){
        if(editor.composing||!saveData()||!backend.flush())return false
        floating.claimMini()
        return true
    }
    function openResult(kind,key){
        if(kind==="备忘录"&&displayMode===1){
            miniClipboard=false;miniBook=true
            miniDesk.locate(key)
        }else if(kind==="记录"||kind==="待办"){
            miniClipboard=false;miniBook=false
            backend.tools.jump(kind,key)
            Qt.callLater(()=>kind==="记录"?editor.focusNote(key):editor.focusTask(key))
        }else if(kind==="灵机一动"||kind==="备忘录"||kind==="桌面贴签"){
            mainWindow.restoreMain()
            mainWindow.openResult(kind,key)
        }else backend.tools.jump(kind,key)
    }
    property bool miniBook:false
    property bool miniClipboard:false
    readonly property bool showingClips:miniClipboard&&displayMode===1
    readonly property bool writing:miniBook&&displayMode===1
    function miniSwitch(kind){
        if(writing&&!miniDesk.save())return
        miniBook=false;miniClipboard=false
        if(editor.composing || kind===backend.kind)return
        let space=backend.tools.space
        recentPages[space+"/"+backend.kind]=backend.pageId
        let previous=recentPages[space+"/"+kind]
        let found=backend.tools.spacePages.find(p=>p.id===previous && p.kind===kind)
        if(!(found?backend.selectPage(previous):backend.tools.switchSpace(space,kind)))return
        if(kind==="notes" && backend.day!==backend.dateOffset(0))backend.today()
        Qt.callLater(()=>(showingClips?miniClips.forceActiveFocus():writing?miniDesk.forceActiveFocus():editor.focusInput()))
    }
    function cycle(by) {
        let pages=backend.tools.spacePages
        if(!busy && pages.length>1) backend.selectPage(pages[(pageIndex+by+pages.length)%pages.length].id)
    }
    property bool liveRequested: visible && expanded && progress===1 && !morph.running && !dragging && prefs.desktop && lens.active && lens.compiled
    onLiveRequestedChanged: {
        if (liveRequested) backend.desktop.start(floating)
        else backend.desktop.stop()
    }
    property bool passive: false
    // Explicit opens must not inherit a visit from the 58px tab. Windows
    // can briefly drop focus while the native window changes geometry.
    property bool explicitMini:false
    property bool hadFocus:false
    Timer {
        id:openingGuard;interval:480
        onTriggered: {
            if(!floating.explicitMini || !floating.expanded || !floating.visible)return
            floating.hadFocus=floating.active
        }
    }
    function claimMini(){
        explicitMini=true
        hadFocus=false
        passive=false
        engaged=true
        openingGuard.restart()
    }
    readonly property bool canDismiss: !quickMode || !explicitMini || (!openingGuard.running && hadFocus)
    // An explicit hotkey can open away from the pointer. Only arm pointer
    // dismissal after an actual visit. Editing and menus own the focus.
    property bool visited:false
    property bool engaged:false
    readonly property bool quickLeave:quickMode && (passive || (visited && !engaged))
    readonly property bool protectedInput:miniFinder.visible||miniBoard.visible||(showingClips&&miniClips.item&&miniClips.item.interacting)||(writing&&miniDesk.interacting)||floatClock.visible || modes.visible || tabs.moving || aiQuick.visible || showQuick.running || dragging || bell.opened || editor.popupOpen || bar.popupOpen || editor.composing
    readonly property bool busy:protectedInput || editor.taskFormOpen || backend.desktopPins.dragging
    property bool animatingEnabled:true
    function startDocked(){
        animatingEnabled=false
        expanded=false
        show()
        animatingEnabled=true
    }
    NumberAnimation { id:morph; target:floating; property:"progress"; easing.type:Easing.BezierSpline
        onFinished:if(!floating.expanded && floating.free)floating.anchor()
    }
    function settle(){
        morph.stop()
        progress=expanded?1:0
        if(!expanded && free)anchor()
    }
    onExpandedChanged:{
        if(!expanded){explicitMini=false;openingGuard.stop()}
        resetMini()
        reveal.stop()
        focusDelay.stop()
        arrival.stop()
        arrival.amount=1
        // Mini mode changes the native bounds once. Do not animate the swap
        // chain, hit rectangle, or keyboard target during shortcut bursts.
        if(quickMode || !animatingEnabled || !Theme.motion || !visible) {
            settle()
            if(visible && quickMode && expanded && animatingEnabled)arrival.play(true,true)
            return
        }
        // Freeze the direction at the instant of reversal. Binding the easing to
        // expanded can otherwise reuse the previous transition for one frame.
        morph.stop()
        morph.from=progress
        morph.to=expanded?1:0
        morph.duration=Math.round((expanded?Theme.island:Theme.slide)*Math.min(1,Math.sqrt(Math.abs(morph.to-progress))))
        morph.easing.bezierCurve=expanded
            ? [.18,.65,.38,1.024,.64,1.024, .79,1.024,.84,1,1,1]
            : [.32,0,.24,1,1,1]
        morph.start()
    }
    Connections {target:Theme; function onMotionChanged(){if(!Theme.motion){floating.completeMini();floating.settle()}}}
    visible:false
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color:"transparent"
    property real tabPreview:-1
    property real panelPreview:-1
    opacity: ((tabPreview>=0?tabPreview:prefs.tab_opacity)*(1-progress)+(panelPreview>=0?panelPreview:prefs.opacity)*progress)/100
    width: Math.min(area.w,Math.round(dockWidth+(panelWidth-dockWidth)*progress))
    height: Math.min(area.h,Math.round(dockHeight+(panelHeight-dockHeight)*progress))
    readonly property real dockX:area.x+(vertical ? (edge==="right"?area.w-width:0) : Math.max(0,Math.min(area.w-width,area.offset)))
    readonly property real dockY:area.y+(vertical ? Math.max(0,Math.min(area.h-height,area.offset)) : edge==="bottom"?area.h-height:0)
    readonly property real freeWeight:free ? Math.min(1,progress) : 0
    readonly property int restX:Math.min(area.x+area.w-width,Math.max(area.x,dockX+(freeX-dockX)*freeWeight))
    readonly property int restY:Math.min(area.y+area.h-height,Math.max(area.y,dockY+(freeY-dockY)*freeWeight))
    Binding {target:floating;property:"x";value:floating.restX;when:!floating.moving;restoreMode:Binding.RestoreNone}
    Binding {target:floating;property:"y";value:floating.restY;when:!floating.moving;restoreMode:Binding.RestoreNone}
    LayoutBoard{id:miniBoard;compact:true}
    FocusPanel{id:floatClock}
    function showPanel() { openPanel(false) }
    // Only transform the scene. Native geometry changes once per completed toggle.
    property real miniPhase:1
    property bool miniClosing:false
    NumberAnimation {
        id:miniSpring;target:floating;property:"miniPhase"
        easing.type:Easing.BezierSpline
        onFinished:floating.completeMini()
    }
    function resetMini(){
        miniSpring.stop()
        miniClosing=false
        miniPhase=1
    }
    function completeMini(){
        let close=miniClosing && visible && quickMode && expanded && !protectedInput
        resetMini()
        if(close){
            foldNow()
            // Apply the tab hit region in the same frame as the final size swap.
            if(!expanded)cornerMask.apply()
        }
    }
    function animateMini(opening,fresh=false){
        miniSpring.stop()
        finishArrival()
        if(fresh)miniPhase=0
        miniClosing=!opening
        let distance=Math.abs((opening?1:0)-miniPhase)
        if(!Theme.motion || distance<.001){completeMini();return}
        miniSpring.from=miniPhase
        miniSpring.to=opening?1:0
        miniSpring.duration=Math.max(65,Math.round((opening?285:165)*Math.sqrt(distance)))
        // Settle from inside the frame so the native rounded mask never clips the bounce.
        miniSpring.easing.bezierCurve=opening
            ? [.16,.63,.30,1,.49,1, .58,1,.62,.944,.72,.944, .83,.944,.88,1,1,1]
            : [.29,.02,.46,.30,.70,.74, .84,.94,.93,1,1,1]
        miniSpring.start()
    }
    onQuickModeChanged:if(!quickMode)resetMini()
    function toggleMini(){
        if(protectedInput)return
        if(visible && expanded && quickMode){
            if(miniClosing){
                claimMini()
                animateMini(true)
                requestActivate();
                (showingClips?miniClips.forceActiveFocus():writing?miniDesk.forceActiveFocus():editor.focusInput())
            }else if(backend.flush()){
                suppressReveal.restart()
                animateMini(false)
            }
            return
        }
        if(!quickMode && (editor.taskFormOpen || !setMode(1)))return
        if(visible && !mainWindow.visible){
            openPanel(false)
            raise()
        }else mainWindow.openPanel()
        if(visible && expanded && quickMode)animateMini(true,true)
    }
    Connections{target:backend.services;function onMiniRequested(){floating.toggleMini()}}
    function captureAction(index,value){
        if(editor.composing || aiQuick.visible || editor.popupOpen || bell.opened)return
        openPanel(false)
        displayMode=0
        editor.fromCapture(index,value)
    }
    function openQuickMenu(){
        if(editor.popupOpen || editor.composing || bell.opened || bar.popupOpen || backend.assistant.busy)return
        openPanel(false)
        displayMode=0
        focusDelay.stop()
        showQuick.restart()
    }
    Shortcut{sequence:"Ctrl+J";enabled:floating.active && !floating.busy;onActivated:floating.openQuickMenu()}
    Timer{id:showQuick;interval:floating.prefs.reduce_motion?16:270
        onTriggered:if(floating.visible && floating.expanded)aiQuick.open()}
    Popup{
        id:aiQuick;objectName:"aiQuickMenu"
        parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        width:Math.min(348,parent.width-20);height:290;padding:16
        background:SheetSurface{}
        ColumnLayout{
            anchors.fill:parent;spacing:10
            RowLayout{
                Label{text:"AI 快捷操作";font.bold:true;font.pixelSize:18;Layout.fillWidth:true}
                GlassButton{text:"关闭";onClicked:aiQuick.close()}
            }
            GridLayout{
                columns:2;Layout.fillWidth:true;columnSpacing:8;rowSpacing:8
                Repeater{
                    model:[["粘贴截图提字",11,"clipboard"],["选择图片识别",10,""],["提取待办",0,""],["整理日报",1,""],["会议纪要",4,""],["翻译为西语",7,""],["润色文字",6,""],["自定义指令",9,""]]
                    GlassButton{
                        required property var modelData
                        Layout.fillWidth:true;text:modelData[0]
                        onClicked:{aiQuick.close();editor.quickAI(modelData[1],modelData[2])}
                    }
                }
            }
            Label{text:"只填入预览，点击发送才调用接口";font.pixelSize:12;color:Theme.secondary}
        }
    }
    RevealMotion{id:arrival;elastic:floating.quickMode;enterTime:floating.quickMode?Theme.slide:Theme.bounce}
    function finishArrival(){
        arrival.stop()
        arrival.amount=1
    }
    function openPanel(quiet) {
        if(miniClosing)animateMini(true)
        if(!free && !visible)reposition()
        visited=false
        engaged=false
        passive=!!quiet
        explicitMini=false
        if(quickMode && !quiet)claimMini()
        reveal.stop()
        if(!visible) {
            expanded=true
            settle()
            arrival.play(true,true)
        } else expanded=true
        show()
        if(!quiet) {
            requestActivate()
            if(quickMode && !protectedInput)(showingClips?miniClips.forceActiveFocus():writing?miniDesk.forceActiveFocus():editor.focusInput())
            else focusDelay.restart()
        }
    }
    Timer {
        id:focusDelay
        interval:16
        onTriggered:{
            if(!floating.visible || !floating.expanded || !floating.active || floating.busy)return
            if(floating.progress<.5)restart()
            else (showingClips?miniClips.forceActiveFocus():writing?miniDesk.forceActiveFocus():editor.focusInput())
        }
    }
    function showMain() {
        if (!backend.flush()) return
        if(writing&&!miniDesk.save())return
        mainWindow.section=showingClips?"clips":writing?"备忘录":"workspace"
        mainWindow.restoreMain()
    }
    function collapse() {
        if (pinned || busy || !backend.flush()) return
        dock()
    }
    function foldNow() {
        if (!editor.composing && backend.flush()) { suppressReveal.restart();dock();reveal.stop() }
    }
    onClosing:function(event){event.accepted=false;foldNow()}
    onVisibleChanged:if(!visible){resetMini();if(free)anchor();reveal.stop();focusDelay.stop();finishArrival();settle()}
    onActiveChanged:{
        if(active && expanded && !passive && !quickMode)focusDelay.restart()
        if(active && explicitMini && !openingGuard.running)hadFocus=true
    }
    onVisibilityChanged:if(floating.visibility===Window.Minimized){anchor();expanded=false;showNormal()}
    Connections {
        target:backend.tools
        function onPrefsChanged(){if(!floating.dragging)floating.reposition()}
        function onTopologyChanged(){floating.anchor()}
        function onMessage(value){if(floating.visible && floating.expanded){toast.text=value;toastTimer.restart()}}
    }
    Label{
        id:toast;z:5;anchors.horizontalCenter:parent.horizontalCenter;anchors.bottom:parent.bottom;anchors.bottomMargin:40
        padding:10;color:"white";visible:toastTimer.running && floating.expanded
        background:Rectangle{radius:13;color:"#253b57"}
        Timer{id:toastTimer;interval:1900}
    }
    function reposition(){
        if(free)return
        let next=backend.tools.screenAt(-99999,0)
        if(JSON.stringify(next)!==JSON.stringify(area)){
            backend.desktop.stop()
            area=next
            if(liveRequested)backend.desktop.start(floating)
        }
    }
    Timer {
        interval:15000; repeat:true; running:floating.visible && !floating.dragging
        onTriggered:{backend.tools.refreshDisplays();floating.reposition()}
    }
    Timer {
        id:hideDelay
        interval:floating.quickLeave && floating.prefs.mini_leave_ms>=0
            ? floating.prefs.mini_leave_ms : Math.max(400,floating.prefs.hide_ms)
        running: floating.canDismiss && floating.visible && floating.expanded && !miniSpring.running && !floating.pinned && !hover.hovered && !floating.busy && (!floating.active || floating.passive || floating.quickLeave)
        onTriggered:if(floating.canDismiss && !floating.busy && !floating.pinned && !hover.hovered && floating.visible && floating.expanded && (!floating.active || floating.passive || floating.quickLeave))floating.collapse()
    }
    Timer { id:suppressReveal; interval:350 }
    Timer { id:reveal; interval:Math.max(100,floating.prefs.hover_ms); onTriggered:if(tab.containsMouse && floating.visible && !floating.expanded && !suppressReveal.running && floating.prefs.activation!=="仅点击")floating.openPanel(true) }
    Shortcut {sequence:"Ctrl+Tab";enabled:floating.active;onActivated:floating.cycle(1)}
    Shortcut {sequence:"Ctrl+Shift+Tab";enabled:floating.active;onActivated:floating.cycle(-1)}
    Shortcut { sequence:"Escape"; enabled:floating.active && !floating.busy; onActivated:floating.foldNow() }
    Rectangle {
        anchors.fill:parent; clip:true; color:"transparent"
        opacity:floating.quickMode ? Math.min(1,floating.miniPhase*1.32) : .42+.58*arrival.amount
        transform:Scale {
            // Pivot at the dock tab, even when clamped to a screen corner.
            origin.x:floating.free?floating.width/2:floating.vertical
                ? (floating.edge==="right"?floating.width:0)
                : Math.min(floating.width,Math.max(0,floating.area.x+floating.area.offset+29-floating.x))
            origin.y:floating.free?floating.height/2:!floating.vertical
                ? (floating.edge==="bottom"?floating.height:0)
                : Math.min(floating.height,Math.max(0,floating.area.y+floating.area.offset+18-floating.y))
            xScale:.91+.09*floating.miniPhase
            yScale:.91+.09*floating.miniPhase
        }
        scale:floating.quickMode ? 1 : Theme.panelScale+(1-Theme.panelScale)*arrival.amount
        transformOrigin:floating.free ? Item.Center : floating.vertical
            ? (floating.edge==="right" ? Item.Right : Item.Left)
            : (floating.edge==="bottom" ? Item.Bottom : Item.Top)
        Lens {
            opacity: floating.textTab ? 1 : Math.min(1, floating.progress * 3)
            id:lens;surface:"floating";tracking:floating.expanded && !floating.dragging
            allowRefraction:floating.expanded && floating.progress===1
            underlay:allowRefraction ? backend.desktop.source : ""
            anchors.fill:parent
            // Animate the decorative surface only, never the window or hit targets.
            readonly property real swell:floating.quickMode && floating.expanded ? arrival.amount : 1
            transform:Scale {
                origin.x:floating.edge==="right"?lens.width:floating.edge==="left"?0:lens.width/2
                origin.y:floating.edge==="bottom"?lens.height:0
                xScale:1-.035*(1-lens.swell);yScale:1-.055*(1-lens.swell)
            }
            radius:Math.min(parent.height/2,floating.dockHeight/2+(Theme.miniCorner-floating.dockHeight/2)*floating.progress*swell)
        }
        Rectangle{
            id:miniMask;anchors.fill:parent;antialiasing:true
            radius:lens.radius;visible:false;layer.enabled:miniWater.active
        }
        Loader{
            id:miniWater
            active:GraphicsInfo.api!==GraphicsInfo.Software && floating.displayMode===1 && floating.expanded && floating.visible && floating.prefs.background==="液态" && Theme.motion
            anchors.fill:parent
            layer.enabled:active
            layer.effect:MultiEffect{maskEnabled:true;maskSource:miniMask;maskThresholdMin:.5;maskSpreadAtMin:1;autoPaddingEnabled:false}
            opacity:Theme.dark?.17:.22
            sourceComponent:Component{LiquidBackground{}}
            onLoaded:item.swell()
        }
        HoverHandler{
            enabled:miniWater.active&&floating.active&&Theme.flowStrength===2
            onPointChanged:if(hovered)Theme.flowPointer=Qt.point(point.position.x/floating.width,point.position.y/floating.height)
            onHoveredChanged:if(!hovered)Theme.flowPointer=Qt.point(-2,-2)
        }
        HoverHandler {
            id:hover
            onHoveredChanged:{
                if(hovered && floating.expanded)floating.visited=true
                if(!hovered && floating.quickMode)floating.finishArrival()
            }
        }
        TapHandler { onPressedChanged:if(pressed){floating.passive=false;floating.engaged=true;floating.resetMini();floating.finishArrival()} }
        MouseArea {
            id:tab; anchors.fill:parent
            opacity:Math.max(0,1-floating.progress*3)
            visible:opacity>0; enabled:!floating.expanded && floating.progress<.05
            hoverEnabled:true
            onEntered:if(!suppressReveal.running && floating.prefs.activation!=="仅点击") reveal.restart()
            onExited:reveal.stop()
            acceptedButtons:Qt.LeftButton | Qt.RightButton
            onPressed:event=>{if(event.button===Qt.RightButton)reveal.stop()}
            onClicked:event=>{if(event.button===Qt.RightButton)floating.openQuickMenu();else floating.showPanel()}
            onDoubleClicked:floating.showPanel()
            objectName:"dockTab"
            ToolTip.visible:containsMouse && floating.prefs.activation==="仅点击"
            ToolTip.text:backend.tools.spacePages[floating.pageIndex].title+" · 滚轮切页 · 右键 AI"
            onWheel:event=>{if(event.angleDelta.y!==0){floating.cycle(event.angleDelta.y>0?-1:1);event.accepted=true}}
            DockFace {
                objectName: "dockFace"
                anchors.centerIn: parent
                visible: !floating.textTab
                kind: floating.prefs.dock_face
                sizeFactor: floating.dockScale
                happy: tab.containsMouse
                motion: !floating.prefs.reduce_motion && tab.enabled
                scale: tab.pressed && motion ? 0.92 : 1
                Behavior on scale { NumberAnimation { duration: Theme.feedback; easing.type: Easing.OutQuad } }
            }
            Label {
                visible: floating.textTab
                anchors.centerIn:parent
                text:backend.inbox.length?"提醒":backend.pageId && backend.pageId!=="@tasks"?backend.tools.spacePages[floating.pageIndex].title.slice(0,2):backend.kind==="tasks"?"待办":"记录"
                font.bold:true;font.pixelSize:Math.round(13*floating.dockScale);color:Theme.ink
            }
            Rectangle{visible:backend.inbox.length>0;anchors.top:parent.top;anchors.right:parent.right;anchors.margins:Math.round(5*floating.dockScale);width:Math.round(8*floating.dockScale);height:width;radius:width/2;color:"#df5540";border.color:Theme.stroke}
        }
        ColumnLayout {
            id:body
            x:floating.mini?9:13; y:13; width:floating.panelWidth-2*x; height:floating.panelHeight-26
            opacity: floating.quickMode ? (floating.expanded?.93+.07*Math.min(1,arrival.amount):0)
                : Math.min(1,Math.max(0,(floating.progress-.36)/.64))
            transform:Translate{
                x:!floating.quickMode && floating.vertical ? (floating.edge==="right"?1:-1)*14*(1-body.opacity) : 0
                y:floating.quickMode || floating.vertical ? 0 : (floating.edge==="bottom"?1:-1)*14*(1-body.opacity)
            }
            visible:opacity>0; enabled:floating.expanded
            spacing:floating.displayMode===1?4:8
            RowLayout {
                Layout.fillWidth:true
                Label {
                    text:backend.focusClock.state.active?"⠿   "+(backend.focusClock.state.paused?"已暂停  ":backend.focusClock.state.rest?"休息  ":"专注  ")+backend.focusClock.state.display:floating.displayMode===1?"⠿   速记    "+backend.dateOffset(0).slice(5).replace("-"," / "):"⠿";textFormat:Text.PlainText; elide:Text.ElideRight; font.bold:true; font.pixelSize:13; color:Theme.secondary; Layout.fillWidth:true; Layout.preferredHeight:floating.displayMode===1?28:36
                    verticalAlignment:Text.AlignVCenter
                    MouseArea {
                        id:dragTitle;objectName:"dockHandle"
                        anchors.fill:parent
                        cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                        property point grab
                        property point origin
                        property var snap:null
                        onPressed:event=>{
                            floating.engaged=true
                            floating.finishArrival()
                            if(morph.running)floating.settle()
                            grab=mapToItem(floating.contentItem,event.x,event.y)
                            origin=mapToGlobal(event.x,event.y)
                            snap=null
                        }
                        function track(px,py){
                            // On Windows dragTarget already reads the global cursor in native DPI.
                            let pt=Qt.platform.pluginName==="windows"?origin:mapToGlobal(px,py)
                            let next=backend.tools.dragTarget(pt.x,pt.y,grab.x,grab.y,
                                snap?snap.screen:"",snap?snap.edge:"")
                            if(!floating.moving && Math.hypot(next.x+grab.x-origin.x,next.y+grab.y-origin.y)<4)return
                            if(snap && snap.x===next.x && snap.y===next.y && snap.screen===next.screen)return
                            if(!floating.moving)floating.moving=true
                            backend.tools.movePanel(floating,next.x,next.y)
                            snap=next
                            let label=floating.isFree(next)?"自由悬浮":next.label
                            if(label!==floating.previewEdge)floating.previewEdge=label
                        }
                        onPositionChanged:event=>{if(pressed)track(event.x,event.y)}
                        onReleased:event=>{
                            if(floating.moving){
                                let freeDrop=floating.isFree(snap)
                                if(freeDrop || floating.quickMode){
                                    // Keep the precise drop point even when a full-size dock
                                    // profile would clamp the mini window to a different offset.
                                    floating.floatAt(snap)
                                    if(floating.quickMode && !freeDrop)
                                        backend.tools.configure({edge:snap.edge,offset:snap.offset,screen:snap.screen})
                                }
                                else{
                                    floating.free=false
                                    backend.tools.configure({edge:snap.edge,offset:snap.offset,screen:snap.screen})
                                }
                            }
                            floating.moving=false
                            snap=null
                            floating.reposition()
                        }
                        onCanceled:{snap=null;floating.moving=false;floating.reposition()}
                    }
                }
                GlassButton{
                    objectName:"findMini";implicitHeight:29;padding:5;quiet:true;font.pixelSize:12;text:"搜索"
                    Accessible.name:"全局搜索";ToolTip.visible:hovered;ToolTip.text:"全局搜索  Ctrl+G";onClicked:miniFinder.show()
                }
                GlassButton{
                    objectName:"layoutMini";quiet:true;implicitHeight:29;padding:5;font.pixelSize:12;text:"排布"
                    visible:!editor.taskFormOpen&&!(floating.writing&&miniDesk.detail)
                    ToolTip.visible:hovered;ToolTip.text:"自由排布当前内容"
                    onClicked:miniBoard.present(floating.writing?miniDesk:floating.showingClips?miniClips.item:editor)
                }
                GlassButton{
                    implicitHeight:29;padding:6;font.pixelSize:12;objectName:"switchMode"
                    text:"•••";Accessible.name:"窗口工具";onClicked:modes.open()
                    GlassMenu{
                        id:modes
                        x:Math.min((parent.width-width)/2,floating.width-parent.mapToItem(null,0,0).x-width-9)
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));text:"主窗";onTriggered:floating.showMain()}
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));text:"日程";onTriggered:bell.clicked()}
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));text:floating.pinned?"取消固定":"固定窗口";onTriggered:backend.tools.configure({pinned:!floating.pinned})}
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));objectName:"timerMode";text:"番茄计时  "+backend.focusClock.state.display;onTriggered:floatClock.begin("")}
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));objectName:"normalMode";text:"标准展开";onTriggered:floating.setMode(0)}
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));objectName:"miniMode";text:"迷你速记";onTriggered:floating.setMode(1)}
                        GlassMenuItem{implicitHeight:Math.min(34,Math.floor((floating.height-34)/7));objectName:"focusMode";text:"专注 · 暂停自动收起";onTriggered:floating.setMode(2)}
                    }
                }
                ReminderBell {id:bell;compact:true;visible:pending>0}
                GlassButton {implicitHeight:29;padding:6;font.pixelSize:12;text:"收起";onClicked:floating.foldNow()}
            }
            RowLayout{
                visible:floating.displayMode===1 && !editor.taskFormOpen
                Layout.fillWidth:true;spacing:2
                Rectangle{Layout.fillWidth:true;implicitHeight:32;radius:15;color:Theme.hoverTint
                SortNav{anchors.fill:parent;anchors.margins:3;horizontal:true;keys:["今日记录","待办事项","备忘录","剪贴板"]
                    NavKey{objectName:"miniNotes";padding:1;font.pixelSize:width<66?11:12;quiet:!accent;text:"今日记录";accent:!floating.writing&&!floating.showingClips&&backend.kind==="notes";onClicked:floating.miniSwitch("notes")}
                    NavKey{objectName:"miniTasks";padding:1;font.pixelSize:width<66?11:12;quiet:!accent;text:"待办事项";accent:!floating.writing&&!floating.showingClips&&backend.kind==="tasks";onClicked:floating.miniSwitch("tasks")}
                    NavKey{objectName:"miniMemo";padding:1;font.pixelSize:width<66?11:12;quiet:!accent;text:"备忘录";accent:floating.writing;onClicked:if(!editor.composing&&(!floating.writing||miniDesk.save())&&backend.flush()){floating.miniClipboard=false;floating.miniBook=true;floating.engaged=true}}
                    NavKey{objectName:"miniClips";padding:1;font.pixelSize:width<66?11:12;quiet:!accent;text:"剪贴板";accent:floating.showingClips;onClicked:if(!editor.composing&&(!floating.writing||miniDesk.save())&&backend.flush()){floating.miniClipboard=true;floating.miniBook=false;floating.engaged=true}}
                }}
            }
            PageBar {onDetach:key=>floating.mainWindow.detachPage(key);visible:!floating.displayMode;onQuickMenu:floating.openQuickMenu();onRequestAssistant:editor.openAssistant();id:bar;Layout.fillWidth:true}
            PageTabs{id:tabs;visible:!floating.displayMode && count>2;Layout.fillWidth:true;Layout.preferredHeight:32}
            PaperDesk{id:miniDesk;host:floating.mainWindow;small:true;visible:floating.writing;Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0;Layout.minimumHeight:0}
            Loader{id:miniClips;active:floating.showingClips;visible:active;sourceComponent:Component{Clips{compact:true}}
                Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0;Layout.minimumHeight:0}
            Editor {id:editor;visible:!floating.writing&&!floating.showingClips;onQuickEdited:{if(miniWater.item)miniWater.item.react();if(floating.miniClosing)floating.animateMini(true);floating.engaged=true;floating.passive=false} compact:true;minimal:floating.displayMode!==0;Layout.fillWidth:true;Layout.fillHeight:true}
            RowLayout {
                visible:!floating.displayMode
                Label {visible:!!backend.desktop.state;text:backend.desktop.state;color:Theme.secondary;font.pixelSize:11}
                Label {visible:!backend.desktop.state || backend.status!=="本机已保存";text:backend.status;color:Theme.secondary;font.pixelSize:11}
                Item {Layout.fillWidth:true}
                Label {Layout.maximumWidth:Math.max(100,floating.width-165);elide:Text.ElideRight;text:backend.syncStatus;color:Theme.secondary;font.pixelSize:11}
                Item{Layout.preferredWidth:30;Layout.preferredHeight:25}
            }
        }
        Item {
            id:grip;objectName:"resizeGrip"
            readonly property bool leftGrip:floating.mini && !floating.free && floating.edge==="right"
            readonly property bool topGrip:floating.mini && !floating.free && floating.edge==="bottom"
            x:leftGrip?0:parent.width-width
            y:topGrip?0:parent.height-height
            width:floating.mini?28:42;height:floating.mini?28:38
            visible:floating.expanded && floating.progress>.98
            Label{anchors.centerIn:parent;text:grip.leftGrip?"◣":grip.topGrip?"◥":"◢";color:Theme.secondary}
            MouseArea {
                id:resize;objectName:"resizeArea";anchors.fill:parent;preventStealing:true
                cursorShape:grip.leftGrip || grip.topGrip?Qt.SizeBDiagCursor:Qt.SizeFDiagCursor
                property bool active:false
                property point start
                property int startW
                property int startH
                property int previewW
                property int previewH
                onPressed:e=>{
                    floating.finishArrival()
                    if(morph.running)floating.settle()
                    start=mapToGlobal(e.x,e.y)
                    startW=previewW=floating.width;startH=previewH=floating.height;active=true
                }
                onPositionChanged:e=>{
                    if(!active)return
                    let pt=mapToGlobal(e.x,e.y),a=floating.area
                    let dx=(pt.x-start.x)*(!floating.free && floating.edge==="right"?-1:1)
                    let dy=(pt.y-start.y)*(!floating.free && floating.edge==="bottom"?-1:1)
                    previewW=Math.min(a.w,Math.max(floating.mini?330:380,startW+dx))
                    previewH=Math.min(a.h,Math.max(floating.mini?245:510,startH+dy))
                }
                onCanceled:active=false
                onReleased:{
                    if(floating.mini)backend.tools.configure({mini_width:previewW,mini_height:previewH})
                    else if(floating.free){
                        floating.area=Object.assign({},floating.area,{width:previewW,height:previewH})
                    }else backend.tools.configure({width:previewW,height:previewH})
                    active=false
                    floating.reposition()
                }
            }
        }
        Label {anchors.centerIn:parent;visible:floating.moving; text:"松开 · "+floating.previewEdge;padding:12;background:Rectangle{radius:15;color:Theme.sheet}}
    }
}
