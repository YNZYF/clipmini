import "Expand.js" as Snippets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    readonly property var localColors:Theme.forWindow(Window.window)
    signal reportRequested()
    function placement(){
        if(composing||taskFormOpen)return null
        if(notes)return {title:"今日记录",scope:"notes:"+backend.pageId+":"+backend.day,rows:backend.tools.placementNotes()}
        return {title:"待办事项",scope:"tasks:"+backend.pageId,rows:taskList.displayed.map(t=>({uid:t.id,title:t.text,kind:t.completed?"已完成":t.due||"待办"}))}
    }
    function openPlaced(uid){
        if(notes)focusNote(uid)
        else{
            let row=backend.tasks.find(t=>t.id===uid)
            if(row)taskPanel.load(row)
        }
    }
    property var parsed:quick.text && !quick.inputMethodComposing?backend.tools.quickTime(quick.text):({})
    function addQuick(literal){
        let t=literal?{}:view.parsed
        if(quick.text.trim() && backend.saveTask("",t.text||quick.text,t.due||"",t.clock||"",t.lead||0)){
            quick.clear();mode.currentIndex=0;backend.persistDrafts();quick.forceActiveFocus()
        }
    }
    signal quickEdited()
    property bool finding:false
    property bool notes:backend.kind==="notes"
    readonly property string activePage:backend.pageId
    // Keep input geometry fixed through page changes.
    RevealMotion{id:pageCue;enterTime:Theme.pageTime}
    onActivePageChanged:if(ready && visible && surfaceVisible)pageCue.play(true,!pageCue.running)
    opacity:.92+.08*pageCue.amount
    property int hit:-1
    property var matches:{
        if(!finding || !notes || !findField.text)return []
        let items=[], pattern=new RegExp(findField.text.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),"gi"), m
        while((m=pattern.exec(editor.text))!==null)items.push(m.index)
        return items
    }
    onMatchesChanged:if(finding && notes){hit=-1;moveHit(1)}
    function moveHit(step){
        if(!matches.length){hit=-1;editor.deselect();return}
        hit=(hit+step+matches.length)%matches.length
        let pos=matches[hit]
        editor.select(pos,pos+findField.text.length)
        let box=editor.positionToRectangle(pos), flick=paperScroll.contentItem
        flick.contentY=Math.max(0,Math.min(flick.contentHeight-flick.height,box.y-flick.height/3))
    }
    function find(){
        finding=true
        findField.forceActiveFocus()
        findField.selectAll()
    }
    function finishFind(){
        finding=false;findField.clear()
        if(notes)editor.deselect()
        focusInput()
    }
    Shortcut{sequence:"Ctrl+F";enabled:view.visible && view.surfaceVisible && !view.composing && !view.taskFormOpen && !view.selecting && (!view.popupOpen || view.finding);onActivated:view.find()}
    Shortcut{sequence:"Escape";enabled:view.visible && view.finding && !view.composing && !view.taskFormOpen && !view.selecting && !assistantSheet.visible;onActivated:view.finishFind()}
    RowLayout{
        visible:view.finding && !view.taskFormOpen
        Layout.fillWidth:true
        GlassField{
            id:findField;objectName:view.compact?"floatFind":"mainFind"
            Layout.fillWidth:true;maximumLength:256
            placeholderText:view.notes?"查找当前记录":"待办、子任务或日期"
            onTextChanged:{
                if(view.selecting)view.finishSelection()
            }
            Keys.onReturnPressed:event=>{if(view.notes)view.moveHit(event.modifiers & Qt.ShiftModifier?-1:1)}
        }
        Label{color:view.localColors.secondary;text:view.notes?(view.hit+1)+"/"+view.matches.length:taskList.count+" 项"}
        GlassButton{visible:view.notes;text:"↑";enabled:view.matches.length>0;onClicked:view.moveHit(-1)}
        GlassButton{visible:view.notes;text:"↓";enabled:view.matches.length>0;onClicked:view.moveHit(1)}
        GlassButton{text:"完成";onClicked:view.finishFind()}
    }
    property bool selecting:false
    property var selectedIds:[]
    function fromCapture(index,value){
        if(!composing && backend.flush())assistantSheet.begin(index>=10?"":value,index,index>=10?value:"")
    }
    function quickAI(index,clip){
        if(!composing && backend.flush())assistantSheet.begin(index>=10?"":backend.kind==="notes"?editor.selectedText:"",index,clip)
    }
    function openAssistant(){
        if(!composing && backend.flush())assistantSheet.begin(backend.kind==="notes"?editor.selectedText:"")
    }
    LazyAssistant{id:assistantSheet;owner:view;compact:view.compact}
    function focusInput(){
        if(backend.kind==="notes") editor.forceActiveFocus()
        else if(taskFormOpen) taskTitle.forceActiveFocus()
        else quick.forceActiveFocus()
    }
    function finishSelection(){ selecting=false;selectedIds=[] }
    property bool minimal:false
    onMinimalChanged:if(minimal){finishSelection();mode.currentIndex=0}
    property bool compact: false
    MarkdownPanel{id:markdown;field:editor}
    property bool popupOpen: noteTools.opened || taskTools.opened || timePicker.visible || taskClock.visible || plan.visible || markdown.visible || finding || assistantSheet.visible || selecting || batchMenu.visible || mode.popup.visible || calendar.visible || taskPanel.visible || noteMenu.visible || datePicker.visible
    readonly property bool rowMenuOpen:editor.bookmarkMode&&(!!editor.activeRail||editor.arranging)
    property bool composing: findField.inputMethodComposing || editor.inputMethodComposing || quick.inputMethodComposing || taskTitle.inputMethodComposing
    property string previousPage: ""
    property bool restoring: true
    property bool surfaceVisible: Window.window ? Window.window.visible : false
    property bool ready: false
    property string noteDocumentKey:""
    property bool syncingNote:false
    // The task page exposes an empty noteText. Do not erase and re-layout
    // the last notes document merely because the user is viewing tasks.
    // Hidden surfaces reconcile from the shared draft before becoming usable.
    function syncNote(){
        if(!ready||!surfaceVisible||!visible||backend.kind!=="notes")return
        const key=backend.pageId+":"+backend.day
        const value=backend.noteText
        if(editor.text!==value || noteDocumentKey!==key){
            let pos=editor.cursorPosition
            syncingNote=true
            try{
                if(noteDocumentKey!==key && editor.text===value && value)editor.text=""
                noteDocumentKey=key
                editor.replaceNote(value)
                editor.cursorPosition=Math.min(pos,editor.length)
            }finally{syncingNote=false}
        }
    }
    Component.onCompleted: { ready=true; restoreDraft();syncNote() }
    onVisibleChanged:if(visible)syncNote()
    onSurfaceVisibleChanged:{
        if(!ready)return
        if(surfaceVisible){restoreDraft();syncNote()}
        else if(assistantSheet.visible)assistantSheet.close()
    }
    function stage(){
        if(!ready || restoring || !surfaceVisible || backend.kind!=="tasks" || previousPage!==backend.pageId) return
        backend.stageDraft(previousPage,{quick:quick.text,form:taskFormOpen,id:taskId,
            text:taskTitle.text,due:due.text,clock:clock.text,lead:lead.value,relativeMinutes:relativeMinutes})
    }
    function restoreDraft(){
        restoring=true
        previousPage=backend.pageId
        resetForm()
        quick.clear()
        if(backend.kind==="tasks" && surfaceVisible){
            let saved=backend.readDraft(previousPage)
            quick.text=saved.quick||""
            if(saved.form && (!saved.id || backend.tasks.some(t=>t.id===saved.id))){
                pageAtOpen=previousPage
                editTask(saved)
            }
        }
        restoring=false
    }
    property int relativeMinutes:0
    property bool advancedLead:false
    property bool taskFormOpen: false
    spacing: 10
    function resetForm() {
        relativeMinutes=0;advancedLead=false;taskFormOpen=false; taskId=""; taskTitle.clear(); due.clear(); clock.clear(); lead.value=0
        stage()
    }
    property string taskId: ""
    function editTask(t) {
        taskId=t.id; taskTitle.text=t.text; due.text=t.due; clock.text=t.clock
        lead.value=t.lead; relativeMinutes=t.relativeMinutes||0;advancedLead=lead.value>0; taskFormOpen=true; taskTitle.forceActiveFocus()
    }
    Connections {
        target: backend
        function onTextChanged() {view.syncNote()}
        function onChanged() {
            if(view.previousPage!==backend.pageId){
                view.finding=false;findField.clear()
                view.restoreDraft()
                view.finishSelection()
                mode.currentIndex=0
            }
        }
    }
    function preset(minutes) {
        let at=backend.dueIn(minutes)
        due.text=at.day;clock.text=at.clock;lead.value=0;advancedLead=false;relativeMinutes=minutes;stage()
    }
    Plan{id:plan;onEdit:row=>{view.pageAtOpen=backend.pageId;view.editTask(row)}}
    property string pageAtOpen: ""
    RowLayout {
        Layout.fillWidth: true
        visible: !view.minimal && backend.kind === "notes"
        GlassButton { text: "‹"; onClicked: backend.shiftDay(-1) }
        GlassButton { text: backend.day; onClicked: calendar.open() }
        GlassButton { text: "›"; onClicked: backend.shiftDay(1) }
        Item { Layout.fillWidth: true }
        GlassButton{objectName:"noteReport";visible:!view.compact;text:"报表";onClicked:view.reportRequested();ToolTip.visible:hovered;ToolTip.text:"当前日期的日报、周报、月报"}
        GlassButton{objectName:view.compact?"miniFindNote":"mainFindNote";visible:!view.finding;text:"查找";glyph:view.compact?"":"search";onClicked:view.find()}
        ActionShelf{id:noteTools;label:"记录工具";text:opened?"收起":"更多"
            GlassButton{text:"Aa";onClicked:markdown.open();ToolTip.visible:hovered;ToolTip.text:"Markdown 预览与格式"}
            GlassButton{text:"撤回";onClicked:backend.undoNote()}
        }
    }
    Rectangle {
        id:paper
        Layout.fillWidth: true
        Layout.fillHeight: true
        visible: backend.kind === "notes"
        color: view.localColors.paper
        radius: 19
        border.color: view.localColors.stroke
        ScrollView {
            id:paperScroll
            anchors.fill: parent
            anchors.margins:view.compact?4:view.width<610?6:12
            clip: true
            RecordArea{viewport:paperScroll.contentItem;
                id: editor
                onNoteAction:(command,value,key)=>{
                    if(command==="复制")backend.copyPlain(value)
                    else if(command==="转待办")backend.tools.transfer("tasks",value)
                    else if(command==="AI")assistantSheet.begin(value)
                    else if(command==="贴桌面"){let a=backend.tools.clipArea();backend.desktopPins.pinClip(value,"",a.cx,a.cy)}
                    else if(command==="关联"){
                        let r=backend.tools.line(editor.text.slice(0,backend.tools.noteOffset(key)).split("\n").length)
                        if(r.id===key)noteMenu.begin(r)
                    }
                }
                snippets:true;compactPage:view.compact;indexStamp:view.compact
                onSelectedTextChanged:selectionDelay.restart()
                textFormat: TextEdit.PlainText
                objectName: view.compact ? "floatingEditor" : "mainEditor"
                text: ""
                placeholderText: view.compact?"随手记一笔…":"写下今天的第一条记录…"
                placeholderTextColor: view.localColors.hint
                color: view.localColors.ink
                font.pixelSize: view.compact ? backend.tools.prefs.mini_size : backend.tools.prefs.journal_size
                entrySpace:view.compact?backend.tools.prefs.mini_space:backend.tools.prefs.journal_space
                showNumbers:view.compact?backend.tools.prefs.mini_numbers:backend.tools.prefs.journal_numbers
                showRules:view.compact?backend.tools.prefs.mini_rules:backend.tools.prefs.journal_rules
                gapPercent:view.compact ? backend.tools.prefs.mini_gap : backend.tools.prefs.journal_gap
                padding: 13
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                persistentSelection: true
                background: RecordTimeline{targetEditor:editor}
                onTextChanged: if (!view.syncingNote && !spacingBusy && activeFocus && text !== backend.noteText) {view.quickEdited();backend.editNote(text)}
            }
        }
        Timer{id:selectionDelay;interval:220;onTriggered:selectionBar.settled=!!editor.selectedText.trim()}
        Rectangle{
            id:selectionBar;objectName:view.compact?"floatSelection":"mainSelection"
            property bool settled:false
            visible:settled && !view.popupOpen && !view.rowMenuOpen && !view.composing && !!editor.selectedText.trim()
            color:view.localColors.sheet;radius:16;border.color:view.localColors.stroke
            width:Math.min(parent.width-12,226);height:44
            anchors.horizontalCenter:parent.horizontalCenter
            y:editor.cursorRectangle.y+editor.y>parent.height/2?6:parent.height-height-6
            RowLayout{
                anchors.fill:parent;anchors.margins:4;spacing:3
                GlassButton{text:"译中文";accent:true;Layout.fillWidth:true;onClicked:view.quickAI(8,"")}
                GlassButton{text:"智利西语";Layout.fillWidth:true;onClicked:view.quickAI(7,"")}
                GlassButton{text:"×";onClicked:selectionBar.settled=false}
            }
        }
    }
    RowLayout {
        visible: backend.kind === "tasks" && !view.taskFormOpen
        Layout.fillWidth: true
        GlassField {
            id: quick
            onTextEdited:view.quickEdited()
            Keys.onPressed:event=>Snippets.expand(quick,event,false)
            onTextChanged:view.stage()
            objectName: view.compact ? "floatingQuick" : "mainQuick"
            Layout.fillWidth:true; implicitHeight:40
            placeholderText:"明天下午三点提醒我开会"
            leftPadding:13; font.pixelSize:15
            background: Rectangle { radius:14; color:view.localColors.card; border.color:quick.activeFocus?view.localColors.ring:view.localColors.stroke }
            onAccepted:if(!inputMethodComposing)view.addQuick(false)
        }
        GlassButton { objectName: view.compact ? "floatingNewTask" : "mainNewTask"; text: "设提醒"; accent:true; onClicked: { view.resetForm(); view.pageAtOpen=backend.pageId; view.taskFormOpen=true; taskTitle.text=view.parsed.text||quick.text
            if(view.parsed.clock){due.text=view.parsed.due;clock.text=view.parsed.clock;lead.value=view.parsed.lead}
            quick.clear(); taskTitle.forceActiveFocus() } }
    }
    RowLayout{
        visible:!view.notes && !view.taskFormOpen && !!view.parsed.clock
        GlassButton{accent:true;Layout.fillWidth:true;objectName:view.compact?"floatSmart":"mainSmart"
            text:view.parsed.clock?view.parsed.due+"  "+view.parsed.clock+(view.parsed.lead?" · 提前 "+view.parsed.lead+" 分":"")+"  添加":""
            onClicked:view.addQuick(false)}
        GlassButton{text:"按原文添加";onClicked:view.addQuick(true)}
    }
    RowLayout{
        visible:!view.notes && !view.parsed.clock && !view.finding && !view.taskFormOpen && !!quick.text.trim() && !quick.inputMethodComposing
        Label{visible:!view.compact;text:"快速添加";color:view.localColors.secondary}
        Repeater{
            model:["今天","明天","5 分后","30 分后"]
            GlassButton{
                required property int index
                required property string modelData
                objectName:(view.compact?"floatQuickDue":"mainQuickDue")+index
                text:modelData
                onClicked:{
                    let at=index>=2?backend.dueIn(index===2?5:30):{day:backend.dateOffset(index),clock:""}
                    if(backend.saveTask("",quick.text,at.day,at.clock,0)){
                        quick.clear();backend.persistDrafts();mode.currentIndex=0;quick.forceActiveFocus()
                    }
                }
            }
        }
    }
    RowLayout {
        visible:backend.kind==="tasks" && !view.taskFormOpen
        Label{visible:!view.compact && view.width>540;text:taskList.sourceRows.length+" 项";font.pixelSize:13;color:view.localColors.secondary}
        GlassChoice {id:mode;onActivated:view.finishSelection();Layout.fillWidth:true;model:["全部","未完成","今天","未来7天","未排期","已完成","高优先级","已过期"]}
        GlassButton{visible:view.selecting;text:"取消";onClicked:view.finishSelection()}
        GlassButton{objectName:view.compact?"miniFindTask":"mainFindTask";visible:!view.finding&&!view.selecting&&!view.compact;text:"查找";glyph:"search";onClicked:view.find()}
        ActionShelf{id:taskTools;objectName:view.compact?"floatTaskTools":"mainTaskTools";visible:!view.selecting;label:"待办工具";text:opened?"收起":"更多"
            GlassButton{visible:view.compact&&!view.finding;text:"查找";onClicked:view.find()}
            GlassButton{text:"看板";onClicked:plan.open()}
            GlassButton{text:"多选";onClicked:view.selecting=true}
            GlassButton{text:"撤回";onClicked:backend.undoAction()}
        }
        GlassButton{
            visible:view.selecting;text:"操作 "+view.selectedIds.length;enabled:view.selectedIds.length>0
            onClicked:batchMenu.open()
            GlassMenu {
                id:batchMenu
                Repeater{
                    model:["完成","重新打开","今天","明天","取消排期","记入日报","删除"]
                    GlassMenuItem{required property string modelData;text:modelData;onTriggered:{
                        if(modelData==="删除")confirmBatch.open()
                        else if(backend.tools.batch(view.selectedIds,modelData))view.finishSelection()
                    }}
                }
            }
        }
    }
    ListView {
        id:taskList; property var orderBoard:HoldOrder{host:taskList}
         objectName:view.compact?"floatTasks":"mainTasks"
        visible: backend.kind === "tasks" && !view.taskFormOpen
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 7
        // Hold only the presentation while the controller commits immediately.
        property var collapsing:[]
        property var displayed:[]
        property var sourceRows: {
            if(!view.surfaceVisible || !view.visible || view.notes)return []
            let terms=findField.text.trim().toLowerCase().split(/\s+/)
            let tasks=!findField.text.trim()?backend.tasks:backend.tasks.filter(t=>{
                let body=[t.text,t.due,t.clock,...(t.options.checklist||[]).map(c=>c.text)].join(" ").toLowerCase()
                return terms.every(word=>body.includes(word))
            })
            let today=backend.dateOffset(0), nextWeek=backend.dateOffset(7)
            switch(mode.currentIndex){
                case 1:return tasks.filter(t=>!t.completed)
                case 2:return tasks.filter(t=>!t.completed && t.due===today)
                case 7:return tasks.filter(t=>!t.completed && t.due && t.due<today)
                case 3:return tasks.filter(t=>!t.completed && t.due>today && t.due<=nextWeek)
                case 4:return tasks.filter(t=>!t.completed && !t.due)
                case 5:return tasks.filter(t=>!!t.completed)
                case 6:return tasks.filter(t=>t.options.priority==="高")
                default:return tasks
            }
        }
        model:displayed
        function syncRows(){
            releaseRows.stop()
            collapsing=[]
            displayed=sourceRows
        }
        onSourceRowsChanged:if(!collapsing.length)displayed=sourceRows
        Component.onCompleted:displayed=sourceRows
        onVisibleChanged:if(!visible && collapsing.length)syncRows()
        Connections{target:Theme;function onMotionChanged(){if(!Theme.motion)taskList.syncRows()}}
        Connections{target:view;function onActivePageChanged(){if(taskList.collapsing.length)taskList.syncRows()}}
        Timer{id:releaseRows;interval:Theme.duration+Theme.bounce+Theme.slide;onTriggered:taskList.syncRows()}
        function complete(row){
            if(collapsing.includes(row.id))return
            if(!Theme.motion || row.completed){backend.toggleTask(row.id);return}
            collapsing=collapsing.concat([row.id])
            if(backend.toggleTask(row.id))releaseRows.restart()
            else syncRows()
        }
        delegate: TaskPaperRow {
            id:tile
            required property int index
            objectName:"taskPaperRow"+modelData.id
            rowIndex:index;done:!!modelData.completed
            selected:view.selecting&&view.selectedIds.includes(modelData.id);hovered:taskHover.hovered
            z:taskRail.moving?15:1
            transform:OrderShift{rail:taskRail}
            required property var modelData
            property bool finishing:taskList.collapsing.includes(modelData.id)
            property real strike:0
            property real shrink:0
            onFinishingChanged:if(finishing)finishMotion.restart()
            SequentialAnimation{
                id:finishMotion
                PauseAnimation{duration:Theme.duration}
                NumberAnimation{target:tile;property:"strike";to:1;duration:Theme.bounce;easing.type:Easing.OutCubic}
                NumberAnimation{target:tile;property:"shrink";to:1;duration:Theme.slide;easing.type:Easing.InOutCubic}
            }
            width: ListView.view.width
            height: Math.max(view.compact?58:66, taskRow.implicitHeight+(view.compact?16:24))*(1-shrink)
            clip:finishing;opacity:1-shrink
            enabled:!finishing
            border.color: taskRail.moving||view.flashKey===modelData.id?view.localColors.ring:"transparent"
            border.width: 2
            HoverHandler{id:taskHover}
            SwipeRail{
                id:taskRail
                rowIndex:tile.index;orderBoard:taskList.orderBoard
                anchors.fill:parent
                visible:!view.selecting
                tag:"task"+tile.modelData.id
                extra:"详情";more:"编辑"
                caption:tile.modelData.text
                tools:["编辑","贴桌面"].concat(tile.modelData.completed?[]:["番茄计时"],["明天","详情","复制","转记录",tile.modelData.completed?"重开":"完成"])
                onAction:label=>{
                    let t=tile.modelData
                    if(label==="贴桌面"){
                        let a=backend.tools.clipArea()
                        backend.tools.message(backend.desktopPins.pinTask(t.id,a.cx,a.cy)?"已钉到桌面":backend.desktopPins.cards.length>=20?"已满 20 个，请先关闭一个":"无法创建贴签")
                    }
                    else if(label==="番茄计时")taskClock.begin(t.id)
                    else if(label==="明天")backend.tools.moveDue(t.id,backend.dateOffset(1))
                    else if(label==="复制")backend.copyPlain(t.text)
                    else if(label==="转记录")backend.tools.transfer("notes",t.text)
                    else if(label==="完成"||label==="重开")taskList.complete(t)
                }
                onPrepare:pinned=backend.tools.rowPinned(tile.modelData.id)
                onPin:backend.tools.arrangeRow(tile.modelData.id,"","pin")
                onFirst:taskPanel.load(tile.modelData)
                onSecond:{view.pageAtOpen=backend.pageId;view.editTask(tile.modelData)}
                onRemove:backend.deleteTask(tile.modelData.id)
                onDropped:i=>{
                    if(i>=0)backend.tools.arrangeRow(tile.modelData.id,taskList.displayed[i].id,"move")
                }
            }
            
            Rectangle{
                visible:!tile.modelData.completed && (late || tile.modelData.options.priority==="高")
                readonly property bool late:!!tile.modelData.due && tile.modelData.due<backend.dateOffset(0)
                x:3;anchors.verticalCenter:parent.verticalCenter;width:3;height:26;radius:1.5
                color:late?view.localColors.warning:view.localColors.accent
            }
            RowLayout {
                id: taskRow
                opacity:taskRail.reveal>0?0:1
                readonly property bool bookmark:view.localColors===Theme.miniColors
                x:bookmark?11+28+5:(view.compact?11:14)
                anchors.verticalCenter:parent.verticalCenter
                width:parent.width-x-(bookmark?11:(view.compact?11:14)+28+(view.compact?5:9))
                spacing:view.compact?5:9
                height:Math.max(42,implicitHeight)
                CheckBox {
                    id: check;objectName:"completeTask"+tile.modelData.id
                    checked:view.selecting?view.selectedIds.includes(modelData.id):tile.finishing || !!modelData.completed
                    onClicked:{
                        if(view.selecting)view.selectedIds=checked?view.selectedIds.concat([modelData.id]):view.selectedIds.filter(k=>k!==modelData.id)
                        else taskList.complete(modelData)
                    }
                    indicator: Rectangle {
                        implicitWidth: 24; implicitHeight:24; radius:12
                        x: (check.width-width)/2; y:(check.height-height)/2
                        border.width:2; border.color:check.checked?view.localColors.selected:view.localColors.hint
                        color:check.checked?view.localColors.selected:"transparent"
                        TickStroke{anchors.fill:parent;marked:check.checked}
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Label { Layout.fillWidth: true; text: modelData.text; textFormat: Text.PlainText; wrapMode: Text.Wrap; color:modelData.completed?view.localColors.secondary:view.localColors.ink; font.strikeout: !!modelData.completed; font.pixelSize:view.compact?15:16;lineHeight:1.15
                        opacity:1-.65*tile.strike
                        Rectangle{anchors.verticalCenter:parent.verticalCenter;height:1.5;color:view.localColors.ink;width:Math.min(parent.width,parent.paintedWidth)*tile.strike}
                    }
                    Label {
                        property var opt:modelData.options
                        visible:!!text; Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:view.compact?11:12; color:view.localColors.secondary
                        text:[opt.priority==="高"?"高优先级":"",opt.repeat||"",opt.checklist && opt.checklist.length?opt.checklist.filter(c=>c.done).length+"/"+opt.checklist.length+" 项":""].filter(Boolean).join(" · ")
                    }
                    Label {
                        visible: !!modelData.due
                        Layout.fillWidth:true;elide:Text.ElideRight
                        property bool overdue:!modelData.completed && modelData.due<backend.dateOffset(0)
                        text:(overdue?"已过期 · ":"")+(modelData.due===backend.dateOffset(0)?"今天":modelData.due===backend.dateOffset(1)?"明天":modelData.due)+(modelData.clock?"  "+modelData.clock+(modelData.lead?" · 提前 "+modelData.lead+" 分钟":" · 准时提醒"):"")
                        color:overdue?view.localColors.warning:view.localColors.secondary;font.pixelSize:view.compact?11:13
                    }
                }
                ProgressRing{items:modelData.options.checklist||[]}
            }
            MoveGrip{
                rail:taskRail;objectName:(view.compact?"miniTaskActionGrip":"taskActionGrip")+tile.modelData.id
                bookmarkNumber:taskRow.bookmark?tile.index+1:0
                x:taskRow.bookmark?11:tile.width-(view.compact?11:14)-width
                anchors.verticalCenter:parent.verticalCenter;width:28
            }
        }
        Label { anchors.centerIn: parent; visible: parent.count===0; text: findField.text || mode.currentIndex ? "没有符合条件的待办" : "没有待办，给今天安排一件事吧"; color: view.localColors.hint; font.pixelSize: 13 }
    }
    Rectangle {
        visible: backend.kind === "tasks" && view.taskFormOpen
        Layout.fillWidth: true
        implicitHeight: form.implicitHeight+22
        Layout.maximumWidth:580
        Layout.alignment:Qt.AlignHCenter
        radius: 17
        color: view.localColors.sheet
        ColumnLayout {
            id: form
            anchors.fill: parent
            anchors.margins: 11
            spacing: view.compact?3:7
            RowLayout {
                Label {text:view.taskId?"编辑待办":"新待办";color:view.localColors.ink;font.pixelSize:18;font.bold:true;Layout.fillWidth:true}
                GlassButton {text:"清除时间";visible:!!clock.text;onClicked:{view.relativeMinutes=0;clock.clear();lead.value=0}}
            }
            GlassField { id: taskTitle; onTextChanged:view.stage(); objectName: view.compact ? "floatingTaskTitle" : "mainTaskTitle"; Layout.fillWidth: true; placeholderText: "需要做什么？"; onAccepted: if(saveButton.enabled) saveButton.clicked() }
            Label {text:"快捷提醒";font.pixelSize:12;color:view.localColors.secondary}
            RowLayout {
                Layout.fillWidth:true
                Repeater {
                    model:[5,15,30,60]
                    GlassButton {
                        required property int modelData
                        objectName:(view.compact?"floatPreset":"mainPreset")+modelData
                        Layout.fillWidth:true
                        accent:view.relativeMinutes===modelData
                        text:modelData===60?"1 小时后":modelData+" 分后"
                        onClicked:view.preset(modelData)
                    }
                }
            }
            RowLayout {
                Layout.fillWidth:true
                GlassButton{text:"今天";accent:due.text===backend.dateOffset(0);Layout.fillWidth:true;onClicked:{view.relativeMinutes=0;due.text=backend.dateOffset(0);view.stage()}}
                GlassButton{text:"明天";accent:due.text===backend.dateOffset(1);Layout.fillWidth:true;onClicked:{view.relativeMinutes=0;due.text=backend.dateOffset(1);view.stage()}}
                GlassButton {text:"明早 9 点";Layout.fillWidth:true;onClicked:{view.relativeMinutes=0;due.text=backend.dateOffset(1);clock.text="09:00:00";lead.value=0}}
            }
            RowLayout {
                Layout.fillWidth:true
                QtObject{id:due;property string text:"";onTextChanged:view.stage();function clear(){text=""}}
                QtObject{id:clock;property string text:"";onTextChanged:view.stage();function clear(){text=""}}
                GlassButton {text:due.text||"选择日期";Layout.fillWidth:true;onClicked:datePicker.open()}
                GlassButton {text:clock.text||"选择时间";Layout.fillWidth:true;objectName:view.compact?"floatChooseTime":"mainChooseTime"
                    onClicked:timePicker.choose(clock.text)}
                GlassButton {visible:!!due.text;text:"清空";onClicked:{view.relativeMinutes=0;due.clear();clock.clear();lead.value=0}}
            }
            RowLayout {
                visible:clock.text.length>0 && view.advancedLead
                Label { text: "提前（分钟）"; color: view.localColors.secondary }
                GlassButton {text:"−";onClicked:lead.value=Math.max(0,lead.value-1)}
                GlassField {
                    id:lead
                    objectName:view.compact?"floatLead":"mainLead"
                    property int value:0
                    onValueChanged:{if(Number(text)!==value||!text) text=String(value);view.stage()}
                    text:"0"
                    horizontalAlignment:Text.AlignHCenter
                    inputMethodHints:Qt.ImhDigitsOnly
                    validator:RegularExpressionValidator{regularExpression:/[0-9]{1,5}/}
                    onTextEdited:{if(Number(text)>43200) text="43200";value=Number(text)}
                    onEditingFinished:text=String(value)
                    Layout.fillWidth:true
                }
                GlassButton {text:"+";onClicked:lead.value=Math.min(43200,lead.value+1)}
            }
            RowLayout {
                Layout.fillWidth: true
                visible: clock.text.length>0 && view.advancedLead
                GlassButton { text:"准时"; onClicked:lead.value=0 }
                GlassButton { text:"5分"; onClicked:lead.value=5 }
                GlassButton { text:"10分"; onClicked:lead.value=10 }
                GlassButton { text:"30分"; onClicked:lead.value=30 }
                GlassButton { text:"1小时"; onClicked:lead.value=60 }
            }
            RowLayout {
                visible:!!clock.text
                Label {
                    Layout.fillWidth:true;wrapMode:Text.Wrap
                    text:view.relativeMinutes && !lead.value ? "保存后 "+view.relativeMinutes+" 分钟提醒" : backend.remindAt(due.text,clock.text,lead.value)
                    color:text.includes("已过")||text.includes("不正确")?view.localColors.warning:view.localColors.success
                    font.pixelSize:12
                }
                GlassButton{text:view.advancedLead?"收起":"提前提醒";onClicked:view.advancedLead=!view.advancedLead}
            }
            RowLayout {
                Item { Layout.fillWidth: true }
                GlassButton { text: "取消"; onClicked: view.resetForm() }
                GlassButton {
                    id: saveButton; objectName: view.compact ? "floatingTaskSave" : "mainTaskSave"; text: "保存"; accent: true
                    enabled: taskTitle.text.trim().length>0
                    onClicked:{
                        const at=view.relativeMinutes?backend.dueIn(view.relativeMinutes):{day:due.text,clock:clock.text}
                        if (backend.saveTask(view.taskId,taskTitle.text,at.day,at.clock,lead.value)) { view.resetForm(); backend.persistDrafts() }
                    }
                }
            }
        }
    }
    Item {visible:view.taskFormOpen;Layout.fillHeight:true}
    CalendarPanel {id:calendar;onSelected:value=>backend.tools.goDay(value)}
    CalendarPanel {id:datePicker;initial:due.text||backend.dateOffset(0);onSelected:value=>{view.relativeMinutes=0;due.text=value;view.stage()}}
    TimePicker {id:timePicker;compact:view.compact
        onSelected:value=>{
            view.relativeMinutes=0
            if(!due.text)due.text=backend.dateOffset(0)
            clock.text=value;view.stage()
        }
    }
    LazyFocus{id:taskClock;owner:view;objectName:view.compact?"miniTaskFocusSurface":"taskFocusSurface"}
    TaskPanel {id:taskPanel;onStartFocus:key=>taskClock.begin(key)}
    function focusTask(key){
        if(taskFormOpen)return
        mode.currentIndex=0
        finishSelection()
        if(finding)finishFind()
        let index=taskList.model.findIndex(t=>t.id===key)
        if(index>=0){
            taskList.positionViewAtIndex(index,ListView.Center)
            taskList.currentIndex=index
            taskList.forceActiveFocus()
            flashKey=key;highlightDelay.restart()
        }
    }
    property string flashKey:""
    Timer{id:highlightDelay;interval:1800;onTriggered:view.flashKey=""}
    function focusNote(key){
        editor.forceActiveFocus()
        editor.cursorPosition=backend.tools.noteOffset(key)
    }
    Relations{
        id:noteMenu
        onNavigate:key=>{backend.tools.jump("记录",key);view.focusNote(key)}
    }
    GlassDialog {
        id:confirmBatch;parent:Overlay.overlay;anchors.centerIn:parent
        title:"删除选中的 "+view.selectedIds.length+" 条待办？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(backend.tools.batch(view.selectedIds,"删除"))view.finishSelection()
    }
    Label {
        visible: !!backend.errorText
        Layout.fillWidth: true
        text: backend.errorText
        color: view.localColors.warning; wrapMode: Text.Wrap; font.pixelSize: 12
    }
}
