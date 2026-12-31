import QtQuick
import QtQuick.Controls
import "Expand.js" as Snippets

// The gutter is a sibling of the rendered glyphs, never part of the document.
TextArea{
    id:field
    readonly property var localColors:Theme.forWindow(Window.window)
    property bool snippets:false
    textFormat:TextEdit.PlainText
    // Qt 6.9+ supplies its own default text-edit context menu. Disable it
    // so a real Windows right click cannot stack a second English menu on
    // the themed row operations. All edit commands remain available below.
    ContextMenu.menu:null
    property bool compactPage:false
    property bool indexStamp:false
    readonly property bool bookmarkMode:snippets&&!!Window.window&&Window.window.miniStyle===true
    property int gapPercent:compactPage?138:158
    onGapPercentChanged:{spaceDelay.restart();scheduleMarks()}
    onLengthChanged:if(length===1)spaceDelay.restart()
    readonly property bool slim:compactPage||width<595
    onSlimChanged:{spaceDelay.restart();scheduleMarks()}
    property int entrySpace:compactPage?7:slim?11:6
    property bool showNumbers:true
    property bool showRules:slim
    onEntrySpaceChanged:{spaceDelay.restart();scheduleMarks()}
    property bool spacingBusy:false
    function spaceEntries(){
        if(!snippets||spacingBusy||inputMethodComposing||!visible)return
        spacingBusy=true
        try{backend.notebook.spaceEntries(textDocument,gapPercent,entrySpace)}finally{spacingBusy=false}
    }
    function replaceNote(value){
        let bulk=snippets && compactPage && value.length>12000 && backend.notebook.noteLayout(textDocument,false)
        let oldWrap=wrapMode
        try{
            if(bulk)wrapMode=TextEdit.NoWrap
            text=value
            if(bulk){
                spacingBusy=true
                try{backend.notebook.spaceEntries(textDocument,gapPercent,entrySpace)}finally{spacingBusy=false}
            }
        }finally{
            if(bulk){
                backend.notebook.noteLayout(textDocument,true)
                wrapMode=oldWrap
                spaceDelay.stop()
            }
        }
        scheduleMarks()
    }
    Timer{id:spaceDelay;interval:16;onTriggered:field.spaceEntries()}
    onVisibleChanged:{if(visible){spaceDelay.restart();scheduleMarks()}else {cancelDrag();scheduleMarks()}}
    onInputMethodComposingChanged:if(!inputMethodComposing)spaceDelay.restart()
    Component.onCompleted:{spaceDelay.restart();scheduleMarks()}
    onLineCountChanged:{spaceDelay.restart();scheduleMarks()}
    onContentHeightChanged:scheduleMarks()
    onWidthChanged:scheduleMarks()
    onHeightChanged:scheduleMarks()
    onFontChanged:scheduleMarks()
    onLeftPaddingChanged:scheduleMarks()
    onPreeditTextChanged:scheduleMarks()
    onOffsetsChanged:scheduleMarks()
    Connections{target:field.viewport;ignoreUnknownSignals:true
        function onContentYChanged(){field.scheduleMarks()}
        function onHeightChanged(){field.scheduleMarks()}
    }
    Connections{target:field.Window.window;ignoreUnknownSignals:true
        function onVisibleChanged(){field.scheduleMarks()}
    }
    readonly property int indexDigits:Math.max(2,String(Math.max(1,offsets.length)).length)
    readonly property real indexCellWidth:Math.max(8,Math.min(14,Math.round(font.pixelSize*.58)))
    readonly property real indexPlateHeight:Math.max(14,Math.min(23,Math.round(font.pixelSize*.96)))
    leftPadding:bookmarkMode?Math.max(29,indexDigits*indexCellWidth+(indexDigits-1)+12):!showNumbers?(snippets?20:rightPadding):
        Math.max(compactPage?25:slim?32:46,indexDigits*indexCellWidth+(indexDigits-1)+(indexStamp?13:9))+(snippets?6:0)
    rightPadding:bookmarkMode?7:snippets?34:compactPage?8:slim?12:22
    topPadding:compactPage?8:slim?11:17
    bottomPadding:12
    color:field.localColors.ink
    selectionColor:field.localColors.selected
    selectedTextColor:"white"
    Keys.onPressed:event=>{
        if(event.key===Qt.Key_Menu||(event.key===Qt.Key_F10&&event.modifiers===Qt.ShiftModifier)){
            field.contextAt(cursorRectangle.x,cursorRectangle.y);event.accepted=true
        }else if(event.matches(StandardKey.Copy) && selectedText){
            backend.copyPlain(selectedText)
            event.accepted=true
        }else if(snippets)Snippets.expand(field,event,true)
    }
    required property var viewport
    readonly property var offsets:{
        let lines=[], body=text, i=0
        while(i<body.length){
            let end=body.indexOf("\n",i)
            if(end<0)end=body.length
            if(end>i && body.slice(i,end).trim())lines.push(i)
            i=end+1
        }
        return lines
    }
    // Force visible block geometry once per layout transaction, rather
    // than repeatedly as text, height, wrapping and scrolling all emit.
    property var marks:[]
    Timer{id:markLayout;interval:0;onTriggered:field.refreshMarksNow()}
    function scheduleMarks(){if(markLayout)markLayout.restart()}
    function refreshMarksNow(){
        markLayout.stop()
        marks=buildMarks()
        syncHandles()
    }
    function buildMarks(){
        let result=[]
        if(!visible || !Window.window || !Window.window.visible || !width || !offsets.length)return result
        const body=text
        let scroll=viewport?viewport.contentY:0, limit=scroll+(viewport?viewport.height:height)
        let start=Math.max(0,positionAt(leftPadding,scroll))
        let lo=0,hi=offsets.length
        while(lo<hi){
            let mid=(lo+hi)>>1
            if(offsets[mid]<=start)lo=mid+1;else hi=mid
        }
        for(let i=Math.max(0,lo-1);i<offsets.length;i++){
            if(offsets[i]>length)break
            let rect=positionToRectangle(offsets[i])
            if(rect.y>limit+40)break
            let newline=body.indexOf("\n",offsets[i]), stop=newline<0?length:newline
            let end=positionToRectangle(Math.min(stop,length))
            result.push({num:i+1,pos:offsets[i],end:stop+1,identity:body.slice(offsets[i],stop),
                         top:rect.y,h:rect.height,span:end.y-rect.y+end.height})
        }
        return result
    }
    function openTextMenu(px,py){
        editContext.x=Math.max(0,Math.min(width-editContext.width,px))
        editContext.y=py
        editContext.open()
    }
    function contextAt(px,py){
        if(snippets){
            if(markLayout.running)refreshMarksNow()
            let at=marks.findIndex(r=>py>=r.top-entrySpace/2&&py<r.top+r.span+entrySpace/2)
            let row=at>=0?rows.itemAt(at):null
            if(row){row.actions.open();return}
        }
        openTextMenu(px,py)
    }
    TapHandler{
        acceptedButtons:Qt.RightButton
        onTapped:field.contextAt(point.position.x,point.position.y)
    }
    GlassMenu{
        id:editContext;objectName:"recordEditContext"
        parent:field;popupType:Popup.Item
        GlassMenuItem{objectName:"recordMenuUndo";text:"撤销";enabled:!field.readOnly&&field.canUndo;onTriggered:field.undo()}
        GlassMenuItem{text:"重做";enabled:!field.readOnly&&field.canRedo;onTriggered:field.redo()}
        MenuSeparator{}
        GlassMenuItem{text:"剪切";enabled:!field.readOnly&&!!field.selectedText;onTriggered:field.cut()}
        GlassMenuItem{text:"复制所选文字";enabled:!!field.selectedText;onTriggered:backend.copyPlain(field.selectedText)}
        GlassMenuItem{objectName:"recordMenuPaste";text:"粘贴";enabled:!field.readOnly&&field.canPaste;onTriggered:field.paste()}
        GlassMenuItem{text:"删除所选文字";enabled:!field.readOnly&&!!field.selectedText;onTriggered:field.remove(field.selectionStart,field.selectionEnd)}
        MenuSeparator{}
        GlassMenuItem{objectName:"recordMenuSelectAll";text:"全选";enabled:field.length>0;onTriggered:field.selectAll()}
    }
    // Observe the original editor press without replacing its native IME or click handling.
    property var activeRail:null
    // Keep the actual pressed delegate alive through auto-scroll. Geometry
    // for the moving copy still uses the latest visible document marks.
    property var handleMarks:[]
    property var handleIdentities:[]
    function syncHandles(){
        // A page switch used to destroy/recreate every visible record grip
        // because marks transiently becomes empty when the page is hidden.
        // Keep the bounded visible snapshot until geometry actually changes.
        if(!snippets||arranging||!visible||!Window.window||!Window.window.visible)return
        const next=marks,previous=handleMarks||[],identities=handleIdentities||[]
        if(!next.length&&offsets.length)return
        // For matched unique visible entries, start at their previous number.
        // Do not recreate delegates just because the user edited text in place:
        // the separate bounded snapshot follows the text without a layout rebuild.
        const now=Date.now()
        const planned=next.map(v=>{
            let old=identities.filter(o=>o.identity===v.identity)
            let unique=old.length===1&&next.filter(n=>n.identity===v.identity).length===1
            let former=unique?old[0]:null
            let changed=former&&former.num!==v.num
            let stillTurning=former&&!changed&&former.oldNum!==v.num&&now-former.flipAt<180
            return Object.assign({},v,{oldNum:changed?former.num:stillTurning?former.oldNum:v.num,
                flipAt:changed?now:stillTurning?former.flipAt:0,numberChanged:!!changed})
        })
        const sameGeometry=next.length===previous.length&&next.every((v,i)=>{
            let o=previous[i];return o.num===v.num&&o.pos===v.pos&&o.end===v.end&&o.top===v.top&&o.h===v.h&&o.span===v.span
        })
        handleIdentities=planned.map(v=>({num:v.num,identity:v.identity,oldNum:v.oldNum,flipAt:v.flipAt}))
        if(sameGeometry&&!planned.some(v=>v.numberChanged))return
        handleMarks=planned
    }
    // A QTextDocument edit emits text, offsets and layout signals in one
    // transaction. Coalesce them before assigning an ordinal identity.
    Timer{id:markRefresh;interval:0;onTriggered:field.syncHandles()}
    onMarksChanged:{let r=activeRail;activeRail=null;if(r&&typeof r.close==="function")r.close();markRefresh.restart()}
    signal noteAction(string command,string value,string key)
    property var handleDragRow:null
    property int sortFrom:-1
    property int sortTo:-1
    property real liftY:0
    property real originY:0
    property real mouseDelta:0
    property real fingerY:0
    Timer{
        interval:22;repeat:true
        running:!!field.handleDragRow&&field.arranging&&!field.landing&&!!field.viewport&&Math.abs(field.mouseDelta)>8&&(field.fingerY+field.mouseDelta<22||field.fingerY+field.mouseDelta>field.viewport.height-22)
        onTriggered:{
            let v=field.viewport,p=field.fingerY+field.mouseDelta
            let step=p<22?-Math.min(13,(22-p)*.45):p>v.height-22?Math.min(13,(p-v.height+22)*.45):0
            if(!step||!v)return
            let y=Math.max(0,Math.min(v.contentHeight-v.height,v.contentY+step))
            if(Math.abs(y-v.contentY)<.5)return
            v.contentY=y
            field.follow(field.handleDragRow,field.mouseDelta)
        }
    }
    property real travel:0
    property bool landing:false
    property var dragRows:[]
    property string dragText:""
    property string dragKey:""
    readonly property bool arranging:sortFrom>=0
    function cancelDrag(){
        land.stop()
        sortFrom=-1;sortTo=-1;landing=false;dragRows=[];dragKey="";handleDragRow=null;syncHandles()
    }
    function resolveLine(pos){
        return backend.tools.lineKey(text.slice(0,pos).split("\n").length)
    }
    function beginHandleSort(row,scene){
        if(!viewport||arranging||inputMethodComposing)return false
        if(activeRail)activeRail.close()
        handleDragRow=row
        let p=mapFromItem(null,scene.x,scene.y)
        fingerY=p.y-viewport.contentY
        deselect();follow(row,0)
        if(!arranging)handleDragRow=null
        return arranging
    }
    function stepRow(row,delta){
        let i=offsets.indexOf(row.pos),dest=i+delta
        if(i<0||dest<0||dest>=offsets.length)return
        let from=resolveLine(row.pos),to=resolveLine(offsets[dest])
        if(from&&to)backend.tools.arrangeRow(from,to,"move")
    }
    Shortcut{sequence:"Escape";enabled:field.arranging||!!field.activeRail;onActivated:{field.cancelDrag();if(field.activeRail)field.activeRail.close()}}
    function follow(row,dy){
        if(landing||inputMethodComposing||!viewport)return
        if(markLayout.running)refreshMarksNow()
        if(!arranging){
            let i=marks.findIndex(r=>r.pos===row.pos)
            if(i<0)return
            let key=resolveLine(row.pos)
            if(!key)return
            originY=viewport.contentY
            dragKey=key;dragText=text;dragRows=marks.slice()
            travel=row.span+entrySpace
            sortFrom=i;sortTo=i
        }
        mouseDelta=dy
        dy+=viewport.contentY-originY
        if(marks.length&&(marks[0].pos<dragRows[0].pos||marks[marks.length-1].pos>dragRows[dragRows.length-1].pos)){
            let all=marks.filter(r=>r.pos<dragRows[0].pos).concat(dragRows,marks.filter(r=>r.pos>dragRows[dragRows.length-1].pos))
            dragRows=all;sortFrom=all.findIndex(r=>r.pos===row.pos)
        }
        liftY=dy
        let target=sortFrom
        let source=dragRows[sortFrom]
        if(dy>0){
            while(target+1<dragRows.length){
                let next=dragRows[target+1]
                if(source.top+source.span+dy<next.top+next.span/2)break
                target++
            }
        }else{
            while(target>0){
                let prev=dragRows[target-1]
                if(source.top+dy>prev.top+prev.span/2)break
                target--
            }
        }
        sortTo=target
    }
    function dropRow(){
        if(!arranging||landing)return
        let a=dragRows[sortFrom],b=dragRows[sortTo]
        landing=true
        liftY=b.top-a.top+(sortTo>sortFrom?b.span-a.span:0)
        land.restart()
    }
    Timer{
        id:land;interval:Theme.motion?155:1
        onTriggered:{
            let from=field.dragKey,to=""
            if(field.visible&&field.dragText===field.text&&field.sortFrom!==field.sortTo)
                to=field.resolveLine(field.dragRows[field.sortTo].pos)
            field.cancelDrag()
            if(from&&to)backend.tools.arrangeRow(from,to,"move")
        }
    }
    PointHandler{
        id:observe
        enabled:field.snippets&&!field.inputMethodComposing&&!field.landing
        acceptedButtons:Qt.LeftButton
        acceptedModifiers:Qt.NoModifier
        onActiveChanged:{
            if(active && field.activeRail){
                if(markLayout.running)field.refreshMarksNow()
                let p=point.pressPosition
                let i=field.marks.findIndex(r=>p.y>=r.top-field.entrySpace/2&&p.y<r.top+r.span+field.entrySpace/2)
                let item=i>=0?rows.itemAt(i):null
                if(field.activeRail&&(!item||field.activeRail!==item.actions))field.activeRail.close()
            }
        }
    }
    Repeater{
        id:rows
        model:field.handleMarks
        delegate:Item{
            required property var modelData
            id:mark
            objectName:"entryMark"+modelData.num
            y:modelData.top;width:field.leftPadding-3;height:modelData.span
            readonly property bool current:field.activeFocus && field.cursorPosition>=modelData.pos && field.cursorPosition<modelData.end
            MechanicalIndex{
                objectName:"recordIndex"+modelData.num
                visible:field.showNumbers||gutterHover.hovered
                anchors.left:parent.left;anchors.leftMargin:field.bookmarkMode?1:field.snippets?6:0;width:parent.width-3-anchors.leftMargin;height:modelData.h
                value:modelData.num;initialValue:modelData.oldNum||modelData.num;initialAt:modelData.flipAt||0;stamp:field.indexStamp
                slots:field.indexDigits;digitWidth:field.indexCellWidth
                miniBookmark:field.bookmarkMode
                plateHeight:Math.min(modelData.h,field.indexPlateHeight+(field.bookmarkMode&&(mark.current||noteGrip.hovered)?3:0))
                emphasized:mark.current
            }
            Rectangle{
                x:parent.width-4;y:4;width:3;height:Math.max(5,modelData.h-8);radius:1.5
                color:field.localColors.accent;visible:!field.bookmarkMode&&field.showNumbers&&parent.current
            }
            Rectangle{
                visible:field.showRules && modelData.num<field.offsets.length
                x:field.leftPadding;y:parent.height+Math.floor(field.entrySpace/2);height:1;width:Math.max(1,field.width-field.leftPadding-field.rightPadding)
                color:field.localColors.outline;opacity:.46
            }
            SwipeRail{
                id:toolsRail
                visible:field.snippets
                tag:"note"+mark.modelData.num
                bodySwipe:false
                bookmarkMenu:field.bookmarkMode
                surface:mark
                group:field
                customSort:({begin:scene=>field.beginHandleSort(mark.modelData,scene),
                    update:(dx,dy)=>{if(field.handleDragRow)field.follow(field.handleDragRow,dy)},finish:()=>field.dropRow(),cancel:()=>field.cancelDrag(),step:delta=>field.stepRow(mark.modelData,delta)})
                width:field.width
                y:-field.entrySpace/2
                height:mark.height+field.entrySpace
                readonly property string value:field.text.slice(mark.modelData.pos,mark.modelData.end-1)
                caption:reveal>0?value:""
                tools:["复制","转待办","AI","贴桌面","关联","选中","文字编辑"]
                canPin:!!key;canDelete:!!key
                onAction:label=>{
                    if(label==="选中"){field.forceActiveFocus();field.select(mark.modelData.pos,mark.modelData.end-1)}
                    else if(label==="文字编辑")field.openTextMenu(field.cursorRectangle.x,mark.y+mark.modelData.h)
                    else field.noteAction(label,value,key)
                }
                property string key:""
                function resolve(pos){
                    return backend.tools.lineKey(field.text.slice(0,pos).split("\n").length)
                }
                onPrepare:{
                    key=resolve(mark.modelData.pos)
                    pinned=backend.tools.rowPinned(key)

                }
                onPin:if(key)backend.tools.arrangeRow(key,"","pin")
                onRemove:if(key)backend.tools.arrangeRow(key,"","remove")
                MoveGrip{
                    rail:toolsRail
                    objectName:"noteActionGrip"+mark.modelData.num
                    id:noteGrip
                    borrowedIndex:field.bookmarkMode
                    anchors.left:field.bookmarkMode?parent.left:undefined
                    anchors.right:field.bookmarkMode?undefined:parent.right
                    anchors.rightMargin:2
                    width:field.bookmarkMode?field.leftPadding-3:implicitWidth
                    y:field.entrySpace/2+Math.max(0,(mark.modelData.h-height)/2)
                    height:Math.max(20,Math.min(28,toolsRail.height-2))
                    // Do not move the native caret or viewport merely to open
                    // row actions. Its own geometry update could retire the
                    // pressed delegate before its popup was even shown.
                    activateAction:field.bookmarkMode?()=>!field.inputMethodComposing:null
                    Rectangle{
                        visible:field.bookmarkMode&&!field.showNumbers&&!gutterHover.hovered
                        width:10;height:17;radius:4;anchors.centerIn:parent
                        color:Theme.miniColors.stampPlate
                        Text{text:"›";anchors.centerIn:parent;color:Theme.miniColors.stampInk;font.pixelSize:13}
                    }
                }
            }
            HoverHandler{id:gutterHover;enabled:field.snippets;cursorShape:Qt.PointingHandCursor}
            ToolTip.visible:!field.bookmarkMode&&gutterHover.hovered&&!field.arranging
            ToolTip.delay:450;ToolTip.text:"点击选择整条 · 右侧六点按钮排序"
            readonly property alias actions:toolsRail
            TapHandler{enabled:!field.bookmarkMode&&field.showNumbers&&!field.arranging;onTapped:{field.forceActiveFocus();field.select(modelData.pos,modelData.end-1)}}
        }
    }

    Rectangle{
        z:100
        visible:field.arranging
        width:field.width;height:field.height
        color:field.bookmarkMode?field.localColors.sheet:Theme.dark?"#1d2b3d":"#f6f9fe"
        Repeater{
            model:field.dragRows
            delegate:Item{
                id:copyRow
                required property var modelData
                required property int index
                objectName:"dragRow"+index
                readonly property bool lifted:index===field.sortFrom
                readonly property real shift:index>field.sortFrom&&index<=field.sortTo?-field.travel:
                    index<field.sortFrom&&index>=field.sortTo?field.travel:0
                property real offset:lifted?field.liftY:shift
                Behavior on offset{
                    enabled:Theme.motion&&(!copyRow.lifted||field.landing)
                    NumberAnimation{duration:Theme.reorderTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}
                }
                width:field.width;height:modelData.span
                y:modelData.top+offset
                z:lifted?2:1
                Rectangle{
                    visible:copyRow.lifted
                    anchors.fill:parent;anchors.margins:-Math.min(3,field.entrySpace/2)
                    anchors.leftMargin:1;anchors.rightMargin:2
                    radius:Math.min(11,height/3);color:field.localColors.sheet
                    border.color:field.localColors.accent
                }
                RecordTrackMark{
                    visible:field.snippets
                    x:2;width:Math.max(1,parent.width-4);height:parent.height
                    inset:field.leftPadding;rowGap:field.entrySpace
                    first:copyRow.modelData.num===1;last:copyRow.modelData.num===field.offsets.length
                    current:copyRow.lifted;lifted:copyRow.lifted;bookmark:field.bookmarkMode
                }
                MechanicalIndex{
                    objectName:"dragIndex"+copyRow.modelData.num
                    visible:field.showNumbers
                    x:field.bookmarkMode?1:field.snippets?6:0;width:field.leftPadding-6-x;height:copyRow.modelData.h
                    value:copyRow.modelData.num+(copyRow.lifted?field.sortTo-field.sortFrom:
                        index>field.sortFrom&&index<=field.sortTo?-1:index<field.sortFrom&&index>=field.sortTo?1:0)
                    initialValue:copyRow.modelData.num;stamp:field.indexStamp;miniBookmark:field.bookmarkMode
                    slots:field.indexDigits;digitWidth:field.indexCellWidth
                    plateHeight:Math.min(copyRow.modelData.h,field.indexPlateHeight)
                    emphasized:copyRow.lifted
                }
                Text{
                    x:field.leftPadding;width:field.width-x-field.rightPadding
                    text:field.dragText.slice(copyRow.modelData.pos,copyRow.modelData.end-1)
                    textFormat:Text.PlainText;font:field.font;color:field.color;wrapMode:Text.Wrap
                    lineHeightMode:Text.FixedHeight
                    lineHeight:lineCount>1?(copyRow.modelData.span-copyRow.modelData.h)/(lineCount-1):copyRow.modelData.h
                }
                Rectangle{
                    visible:field.showRules&&!copyRow.lifted
                    x:field.leftPadding;y:parent.height+Math.floor(field.entrySpace/2)
                    height:1;width:Math.max(1,field.width-x-field.rightPadding);color:field.localColors.outline;opacity:.46
                }
            }
        }
    }
}
