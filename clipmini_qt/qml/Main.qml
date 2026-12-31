import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Effects
import QtQuick.Window

ApplicationWindow {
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
    id: main
    property bool dockOnLaunch:backend.tools.prefs.start_docked
    visible: !dockOnLaunch
    Component.onCompleted:{
        if(dockOnLaunch) floating.startDocked()
        main.visible=!dockOnLaunch
    }
    flags:Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint | Qt.WindowSystemMenuHint
    WindowFrame{host:main}
    HoverHandler{
        id:flowHover
        enabled:main.active && Theme.motion && Theme.flowStrength===2 && backend.tools.prefs.background==="液态"
        onPointChanged:if(hovered)Theme.flowPointer=Qt.point(point.position.x/main.width,point.position.y/main.height)
        onHoveredChanged:if(!hovered)Theme.flowPointer=Qt.point(-2,-2)
    }
    TapHandler{
        gesturePolicy:TapHandler.DragThreshold
        onPressedChanged:if(pressed)Theme.themeOrigin=Qt.point(point.position.x/main.width,point.position.y/main.height)
    }
    LazySurface{id:knowledge;owner:main;property int lastRange:1;factory:Component{Knowledge{dateRange:knowledge.lastRange;onAsk:value=>desk.launch(value,false,12)}}
        onReleasing:surface=>knowledge.lastRange=surface.dateRange}
    function openKnowledge(){
        if(!backend.flush())return
        main.navigate("全局搜索")
        Qt.callLater(()=>knowledge.call("openSearch",searchPage.searchText))
    }
    LazySurface{id:reports;owner:main;factory:Component{WorkReport{}}}
    function openReports(){
        if(!backend.flush())return
        if(backend.kind!=="notes"&&!backend.tools.switchSpace(backend.tools.space,"notes"))return
        main.section="workspace"
        reports.call("openDay",backend.day)
    }
    function openResult(kind,value){
        if(kind==="备忘录"||kind==="灵机一动"){
            if(!papers.save()||!backend.flush())return
            main.section=kind;papers.openSearch(value);return
        }
        backend.tools.jump(kind,value)
        if(!["常用","剪贴板"].includes(kind)){main.section="workspace";main.focusEditor(kind,value)}
    }
    function openScreenshot(){screenshot.begin()}
    function openFocus(){clockPanel.begin("")}
    function openPins(){pinManager.open()}
    function copyDaily(){if(backend.flush()){backend.copyClip(backend.tools.report("日报"));backend.tools.message("已复制日报")}}
    Shortcut{sequence:"Ctrl+Shift+F";onActivated:main.openKnowledge()}
    width: 960; height: 660
    minimumWidth: 650; minimumHeight: 564
    title: "轻延 · 3.0.52"
    color:"transparent"
    WindowCorners{host:main;radius:Theme.mainCorner}
    function openPanel(){
        if(!backend.flush())return
        floating.showPanel()
        if(floating.visible)main.hide()
        floating.raise()
    }
    Connections {
        target:backend.services
        function onShowRequested(){
            if(backend.tools.prefs.hotkey_panel){main.openPanel();return}
            if(!main.visible || main.visibility===Window.Minimized || !main.active){
                main.restoreMain()
                return
            }
            if(!backend.flush())return
            main.hide()
            floating.startDocked()
        }
    }
    function restoreMain() {
        floating.hide()
        let restoring = !main.visible || main.visibility===Window.Minimized
        main.showNormal()
        if(restoring) {returnMotion.play(true,true);if(waterLayer.item)Qt.callLater(waterLayer.item.swell)}
        main.raise()
        main.requestActivate()
    }
    property var memoTarget:null
    readonly property bool narrow:width<825
    property string section: "workspace"
    function navigate(target){if(target==="工作报表"){openReports();return}if(backend.flush())main.section=target}
    onSectionChanged:if(section==="工作报表")openReports()
    onClosing: function(close) {
        close.accepted=false
        if(backend.flush()){main.hide();floating.startDocked();floating.settle()}
    }
    Rectangle {
        id:wallMask;antialiasing:true
        width:main.width; height:main.height; radius:Theme.mainCorner
        visible:false
        layer.enabled:GraphicsInfo.api!==GraphicsInfo.Software
    }
    background: Rectangle {
        id:appBackdrop
        // Radius alone does not clip wallpaper, animated water or decorations.
        layer.enabled:wallMask.layer.enabled
        layer.effect:MultiEffect {maskEnabled:true;maskSource:wallMask;maskThresholdMin:0.5;maskSpreadAtMin:1;autoPaddingEnabled:false}
        antialiasing:true
        radius:Theme.mainCorner
        property var prefs:backend.tools.prefs
        color:Theme.ground
        EdgeMotif{anchors.fill:parent;anchors.margins:wallMask.layer.enabled?0:10;z:2;visible:parent.prefs.background!=="图片" && (parent.prefs.background!=="液态" || Theme.effectIndex<5)}
        Loader{id:waterLayer;anchors.fill:parent;z:1;active:parent.prefs.background!=="图片";sourceComponent:Component{LiquidBackground{}}}
        Image{
            id:photo;onStatusChanged:if(status===Image.Ready && !wallMask.layer.enabled)softwarePhoto.requestPaint();visible:wallMask.layer.enabled;objectName:"wallpaper";z:1;anchors.fill:parent;clip:true;fillMode:Image.PreserveAspectCrop
            asynchronous:true;cache:false;source:parent.prefs.background==="图片"?backend.tools.wallpaperUrl:""
            Rectangle{anchors.fill:parent;color:Theme.sheet;opacity:Math.max(.2,Math.min(.9,backend.tools.prefs.veil/100));visible:photo.status===Image.Ready}
        }
        // The software backend has no shader mask. Paint a cached crop only
        // when its image or geometry changes.
        Canvas {
            id:softwarePhoto
            anchors.fill:parent
            visible:!wallMask.layer.enabled && photo.source.toString()!==""
            property url imageUrl:visible?photo.source:""
            property url loaded:""
            onImageUrlChanged:{
                if(loaded.toString())unloadImage(loaded)
                loaded=imageUrl
                if(loaded.toString())loadImage(loaded)
                requestPaint()
            }
            onImageLoaded:requestPaint()
            onWidthChanged:requestPaint()
            onHeightChanged:requestPaint()
            onPaint:{
                const c=getContext("2d")
                c.reset()
                if(!loaded.toString() || !isImageLoaded(loaded))return
                const size=photo.sourceSize
                if(!size.width || !size.height)return
                const scale=Math.max(width/size.width,height/size.height)
                const w=size.width*scale,h=size.height*scale
                c.beginPath()
                c.roundedRect(0,0,width,height,Theme.mainCorner,Theme.mainCorner)
                c.clip()
                c.drawImage(loaded,(width-w)/2,(height-h)/2,w,h)
            }
            Rectangle{anchors.fill:parent;radius:Theme.mainCorner;color:Theme.sheet;opacity:Math.max(.2,Math.min(.9,backend.tools.prefs.veil/100))}
        }
    }
    RevealMotion {id:returnMotion;enterTime:Theme.slide}
    RowLayout {
        opacity:.5+.5*returnMotion.amount
        // Content stays at its final interactive geometry while opacity arrives.
        anchors.fill: parent
        anchors.margins: 15;anchors.topMargin:42
        spacing: main.narrow?9:16
        Lens {
            objectName:"navigationLens"
            Layout.preferredWidth: main.narrow?112:190
            Layout.fillHeight: true
            radius: 24
            backdropSource:appBackdrop

            ColumnLayout {
                anchors.fill: parent; anchors.margins: main.narrow?7:12; spacing: main.height<640?4:8
                Label { text: "轻延"; color: Theme.ink; font.pixelSize: main.narrow?17:22; font.bold:true;visible:main.height>=640 }


                SortNav{
                    id:sideNav;Layout.fillWidth:true;cell:main.height<640?31:35;gap:main.height<640?4:7
                    keys:["今日记录","待办事项","剪贴板","每日回顾","全局搜索","灵机一动","备忘录","恢复中心","格式转换"]
                    selection:main.section==="workspace"?(backend.kind==="notes"?"今日记录":"待办事项"):main.section==="clips"?"剪贴板":main.section
                    NavKey{objectName:"sideNav0";text:"今日记录";glyph:"note";accent:main.section==="workspace"&&backend.kind==="notes";onClicked:if(backend.tools.switchSpace(backend.tools.space,"notes"))main.section="workspace"}
                    NavKey{objectName:"sideNav1";text:"待办事项";glyph:"check";accent:main.section==="workspace"&&backend.kind==="tasks";onClicked:if(backend.tools.switchSpace(backend.tools.space,"tasks"))main.section="workspace"}
                    NavKey{objectName:"sideNav2";text:"剪贴板";glyph:"clip";accent:main.section==="clips";onClicked:main.navigate("clips")}
                    NavKey{objectName:"sideNav3";text:"今时今日";navKey:"每日回顾";glyph:"review";accent:main.section==="每日回顾";onClicked:main.navigate("每日回顾")}
                    NavKey{objectName:"sideNav4";text:"全局搜索";glyph:"search";accent:main.section==="全局搜索";onClicked:main.navigate("全局搜索")}
                    NavKey{objectName:"sideNav5";text:"灵机一动";glyph:"idea";accent:main.section==="灵机一动";onClicked:main.navigate("灵机一动")}
                    NavKey{objectName:"sideNav6";text:"备忘录";glyph:"memo";accent:main.section==="备忘录"||papers.dragRow!==null;Component.onCompleted:main.memoTarget=this;onClicked:main.navigate("备忘录")}
                    NavKey{objectName:"sideNav7";text:"恢复中心";glyph:"history";accent:main.section==="恢复中心";onClicked:main.navigate("恢复中心")}
                    NavKey{objectName:"sideNav8";text:"格式转换";glyph:"convert";accent:main.section==="格式转换";onClicked:main.navigate("格式转换")}
                }
                Item { Layout.fillHeight: true }
                Rectangle{Layout.fillWidth:true;implicitHeight:1;color:Theme.divider}
                RowLayout{
                    Layout.fillWidth:true;spacing:4
                    GlassButton{Layout.fillWidth:true;glyph:main.narrow?"":"settings";text:"设置";quiet:main.section!=="settings";accent:main.section==="settings";onClicked:main.navigate("settings")}
                    ActionShelf{label:"截图、桌面与窗口";text:opened?"收起":"系统";cell:130
                        GlassButton{text:"截图";onClicked:main.openScreenshot()}
                        GlassButton{text:"贴签与分区 "+pinManager.count+"/20";onClicked:main.openPins()}
                        GlassButton{text:"收起到悬浮窗";onClicked:main.openPanel()}
                        GlassButton{text:"退出轻延";destructive:true;onClicked:main.quitSafely()}
                    }
                }
            }
        }
        ColumnLayout {
            id:workspace;objectName:"mainWorkspaceMotion"
            readonly property string currentSection:main.section
            onCurrentSectionChanged:if(main.visible && pageMotion)pageMotion.play(true,!pageMotion.running)
            RevealMotion{id:pageMotion;objectName:"mainPageMotion";enterTime:Theme.pageTime}
            opacity:.46+.54*Math.min(1,pageMotion.amount)
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: main.height<620?8:14
            RowLayout {
                Layout.fillWidth: true
                Label { transform:Translate{y:Theme.pageTravel*(1-pageMotion.amount)} text: main.section==="workspace" ? (backend.kind==="notes" ? "记录" : "待办") : main.section==="clips" ? "剪贴板" : main.section==="settings"?"设置":main.section==="每日回顾"?"今时今日":main.section; font.pixelSize: 25; font.bold:true; color:Theme.ink }
                Item { Layout.fillWidth: true }
                Label { visible:main.width>870; text: backend.syncStatus; font.pixelSize: 11; color:Theme.secondary }
                GlassButton{
                    objectName:"focusStatus";visible:backend.focusClock.state.active
                    text:(backend.focusClock.state.paused?"暂停 ":backend.focusClock.state.rest?"休息 ":"番茄 ")+backend.focusClock.state.display
                    quiet:true;accent:true;implicitHeight:30;font.pixelSize:12
                    onClicked:main.openFocus()
                }
                GlassButton{objectName:"quickCommands";text:main.narrow?"指令":"快捷指令";glyph:main.narrow?"":"search";font.pixelSize:12;implicitHeight:30;onClicked:main.openCommands();ToolTip.visible:hovered;ToolTip.text:"快捷指令 · Ctrl+K"}
                ActionShelf{id:mainTools;objectName:"mainTools";text:opened?"收起":"更多";label:"布局、AI与日程";cell:125
                GlassButton{
                    objectName:"layoutMain"
                    visible:["workspace","clips","每日回顾","全局搜索","灵机一动","备忘录","恢复中心"].includes(main.section)&&
                            !(main.section==="workspace"&&editor.taskFormOpen)&&!(papers.visible&&papers.detail)&&!(recoveryPage.visible&&recoveryPage.item)
                    text:"自由排布";font.pixelSize:12;implicitHeight:30; padding:6
                    ToolTip.visible:hovered;ToolTip.text:"把当前页的内容拖到任意位置"
                    onClicked:board.present(main.section==="workspace"?editor:main.section==="clips"?historyPage:
                        main.section==="每日回顾"?dayPage:main.section==="全局搜索"?searchPage:main.section==="恢复中心"?recoveryPage:papers)
                }
                GlassButton{text:"AI 对话";onClicked:main.openDesk()}
                ReminderBell {}
                GlassButton{visible:main.section==="workspace"&&backend.kind==="notes";text:"复制日报";onClicked:main.copyDaily()}
                }
            }
            PageBar {onDetach:key=>main.detachPage(key);onQuickMenu:editor.openAssistant();onRequestAssistant:editor.openAssistant(); visible:main.section==="workspace"; Layout.fillWidth:true; }
            ZoomPane{
                id:contentZoom;objectName:"mainSectionZoom"
                Layout.fillWidth:true;Layout.fillHeight:true
                section:main.section==="workspace"?(backend.kind==="notes"?"notes":"tasks"):
                    ({"clips":"clips","每日回顾":"review","全局搜索":"search","灵机一动":"spark","备忘录":"memo",
                      "恢复中心":"recovery","格式转换":"conversion","工作报表":"reports","常用语":"snippets"}[main.section]||"")
                Editor { id:editor; onReportRequested:main.openReports();onQuickEdited:if(waterLayer.item)waterLayer.item.react(); visible:main.section==="workspace"; Layout.fillWidth:true; Layout.fillHeight:true }
                Clips { id:historyPage;visible:main.section==="clips";Layout.fillWidth:true;Layout.fillHeight:true }
                Loader{
                    id:conversionLoader
                    visible:main.section==="格式转换"
                    property bool retained:false
                    active:visible||retained
                    Layout.fillWidth:true;Layout.fillHeight:true
                    onVisibleChanged:{
                        if(visible){releaseConversion.stop();retained=true}
                        else if(retained)releaseConversion.restart()
                    }
                    Timer{id:releaseConversion;interval:4500;onTriggered:conversionLoader.retained=false}
                    sourceComponent:Component{ConversionPage{}}
                }
                // Settings contain dozens of controls and ten animated dock
                // previews. Do not create them on every cold launch. Retain
                // the page after the first real visit, including any draft.
                Loader{
                    id:preferences;objectName:"settingsLoader"
                    property bool retained:false
                    property string rememberedGroup:""
                    property real rememberedY:0
                    active:visible||retained
                    visible:main.section==="settings"
                    Layout.fillWidth:true;Layout.fillHeight:true
                    source:active?"Preferences.qml":""
                    onLoaded:{
                        retained=true
                        item.expandedGroup=rememberedGroup
                        Qt.callLater(()=>{if(item&&visible)item.contentItem.contentY=Math.min(rememberedY,Math.max(0,item.contentItem.contentHeight-item.availableHeight))})
                    }
                    onVisibleChanged:{
                        if(visible){settingsIdle.stop();retained=true}
                        else if(retained)settingsIdle.restart()
                    }
                    Connections{target:preferences.item;ignoreUnknownSignals:true
                        function onCanReleaseChanged(){if(preferences.item.canRelease&&!preferences.visible)settingsIdle.restart()}
                    }
                    Timer{id:settingsIdle;interval:5000;repeat:false;onTriggered:{
                        if(preferences.visible||!preferences.item||!preferences.item.canRelease)return
                        preferences.rememberedGroup=preferences.item.expandedGroup
                        preferences.rememberedY=preferences.item.contentItem.contentY
                        preferences.retained=false
                    }}
                }
                Daily {
                    id:dayPage
                    onSummary:value=>desk.launch(value,false,1)
                    visible:main.section==="每日回顾";Layout.fillWidth:true;Layout.fillHeight:true
                    onJump:(kind,key)=>{backend.tools.jump(kind,key);main.section="workspace";main.focusEditor(kind,key)}
                }
                Recovery { id:recoveryPage;visible:main.section==="恢复中心";Layout.fillWidth:true;Layout.fillHeight:true }
                PaperDesk{id:papers;host:main;visible:main.section==="灵机一动"||main.section==="备忘录";Layout.fillWidth:true;Layout.fillHeight:true}
                Organizer { id:searchPage;section:main.section;visible:["常用语","全局搜索"].includes(section);Layout.fillWidth:true;Layout.fillHeight:true;onNavigate:(kind,key)=>main.openResult(kind,key);onKnowledgeRequested:main.openKnowledge() }
            }
            RowLayout {
                Layout.fillWidth:true
                GlassButton{visible:main.section==="常用语";text:"返回灵机一动";onClicked:main.section="灵机一动"}
                Label { Layout.maximumWidth:240;elide:Text.ElideRight;text:backend.status; color:Theme.secondary; font.pixelSize:12 }
                Item { Layout.fillWidth:true }
                Item {
                    id:wordCounter
                    visible:main.section==="workspace" && backend.kind==="notes"
                    readonly property int total:backend.noteText.length
                    property int previous:0
                    property int startValue:0
                    property bool ready:false
                    property bool rolling:false
                    implicitWidth:Math.max(wordLabel.implicitWidth,wordRoll.item?wordRoll.item.implicitWidth:0)
                    implicitHeight:Math.max(wordLabel.implicitHeight,wordRoll.item?wordRoll.item.implicitHeight:0)
                    Component.onCompleted:{previous=total;ready=true}
                    onTotalChanged:{
                        if(ready&&visible&&Theme.motion){
                            if(!rolling){startValue=previous;rolling=true}
                            else if(wordRoll.item)wordRoll.item.value=total
                            pauseRoll.restart()
                        }else rolling=false
                        previous=total
                    }
                    onVisibleChanged:if(!visible)rolling=false
                    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion)wordCounter.rolling=false}}
                    Timer{id:pauseRoll;interval:680;onTriggered:wordCounter.rolling=false}
                    Label{id:wordLabel;anchors.centerIn:parent;visible:!wordCounter.rolling;text:wordCounter.total+" 字";color:Theme.secondary;font.pixelSize:12}
                    Loader{
                        id:wordRoll;active:wordCounter.rolling;anchors.centerIn:parent
                        sourceComponent:Component{RollingNumber{objectName:"noteWordFlow";digitPrefix:"wordFlow-";value:wordCounter.startValue;digits:Math.max(3,String(value).length);suffix:" 字";ink:Theme.secondary}}
                        onLoaded:Qt.callLater(()=>{if(item)item.value=wordCounter.total})
                    }
                }
            }
        }
    }
    ConversionRing{suppressIdle:main.visible&&main.section==="settings"}
    Loader{
        id:progressWindow
        property bool used:false
        active:used||backend.conversion.active.length>0||backend.conversion.conflicts.length>0
        source:active?"ConversionProgress.qml":""
        onLoaded:{item.suppressIdle=Qt.binding(()=>main.visible&&main.section==="settings");Qt.callLater(()=>{if(item)used=true})}
    }
    Connections{target:backend.conversion;function onPanelRequested(){main.restoreMain();main.section="格式转换"}
        function onNotice(value){if(main.visible){toast.text=value;toastTimer.restart()}}}
    LazySurface{id:board;owner:main;factory:Component{LayoutBoard{}}}
    LazyFocus{id:clockPanel;owner:main;objectName:"mainFocusSurface"}
    LazySurface{id:commands;owner:main;factory:Component{Commands{host:main}}}
    function focusEditor(kind,key){
        Qt.callLater(()=>{
            if(kind==="记录")editor.focusNote(key)
            else if(kind==="待办")editor.focusTask(key)
            else editor.focusInput()
        })
    }
    function openCommands(){
        if(editor.composing || backend.assistant.panelOpen || !backend.flush())return
        if(!visible || visibility===Window.Minimized)restoreMain()
        else {raise();requestActivate()}
        commands.open()
    }
    Connections{target:backend.services;function onCommandRequested(){main.openCommands()}}
    Shortcut {sequence:"Ctrl+K";onActivated:main.openCommands()}
    Label {
        id:toast;anchors.horizontalCenter:parent.horizontalCenter;anchors.bottom:parent.bottom;anchors.bottomMargin:28;visible:toastTimer.running
        padding:12;color:"white";background:Rectangle{radius:15;color:"#263c55"}
        Timer{id:toastTimer;interval:2400}
        Connections{target:backend.tools;function onMessage(value){toast.text=value;toastTimer.restart()}}
    }
    PinManager{id:pinManager}
    LazySurface{id:screenshot;owner:main;objectName:"screenshotSurface";property int lastSize:18;property string lastInk:"#ff453a";factory:Component{Screenshot{fontSize:screenshot.lastSize;ink:screenshot.lastInk;onAnalyze:mode=>desk.launch("",false,mode)}}
        onReleasing:surface=>{screenshot.lastSize=surface.fontSize;screenshot.lastInk=surface.ink}}
    Connections{target:backend.services;function onScreenshotRequested(){screenshot.begin()}}
    Connections{target:backend.desktopPins;function onMessage(value){toast.text=value;toastTimer.restart()}}
    LazySurface{
        id:region;owner:main;factory:Component{Region{
        onSelected:box=>{
            if(backend.assistant.panelOpen || backend.assistant.busy)return
            if(!backend.tools.readRegion(box)){backend.tools.message("截图失败，请检查屏幕权限或缩小范围");return}
            desk.launch("",false,11)
        }
        }}
    }
    Connections{target:backend.services;function onRegionRequested(){region.begin()}}
    Component{id:sheetWindow;PageWindow{}}
    property var windows:[]
    function flushSheets(){
        for(let w of windows){
            if(w && !w.save()){w.showNormal();w.raise();w.requestActivate();return false}
        }
        return true
    }
    function quitSafely(){
        if(papers.save() && flushSheets() && backend.flush()){pinManager.saveAll();backend.desktopPins.beginShutdown();Qt.quit()}
    }
    Connections{target:backend;function onDailyReady(value){desk.launch(value,false,1)}}
    function detachPage(key){
        if(!backend.flush())return
        let day=backend.day
        let prior=windows.find(w=>w && w.pageKey===key && (w.tasks || w.day===day))
        if(prior){if(prior.folded)prior.fold();prior.showNormal();prior.raise();prior.requestActivate();return}
        let w=sheetWindow.createObject(main,{host:main,pageKey:key,day:day})
        if(!w)return
        windows.push(w)
        w.dismissed.connect(()=>{windows=windows.filter(x=>x!==w)})
        w.show();w.raise();w.requestActivate()
    }
    LazySurface{id:desk;owner:main;factory:Component{DeskChat{}}}
    function openDesk(){desk.launch("",false)}
    Shortcut{sequence:"Ctrl+Shift+J";onActivated:main.openDesk()}
    Connections{target:backend.services;function onSelectionReady(text){desk.launch(text,true)}}
    CaptureBar{
        suppress:main.active && main.section==="备忘录"
        onChosen:(mode,value)=>{
            if(main.visible && main.visibility!==Window.Minimized){
                main.requestActivate()
                editor.fromCapture(mode,value)
            }else floating.captureAction(mode,value)
        }
    }
    Component{id:clipComponent;ClipPanel{}}
    property var clipboardPanel:null
    Connections{
        target:backend.services
        function onClipRequested(){
            if(!main.clipboardPanel || !main.clipboardPanel.visible || main.clipboardPanel.leaving)
                backend.services.rememberClipTarget()
            if(!main.clipboardPanel)main.clipboardPanel=clipComponent.createObject(main)
            if(main.clipboardPanel)main.clipboardPanel.toggle()
        }
    }
    AlarmWindow {}
    FloatingWindow {
        id:floating;mainWindow:main
        tabPreview:preferences.item?preferences.item.tabPreview:-1
        panelPreview:preferences.item?preferences.item.panelPreview:-1
        dockScalePreview:main.visible&&preferences.visible&&preferences.item&&preferences.item.dockSizeAdjusting?preferences.item.dockSizeValue/100:0
    }
}
