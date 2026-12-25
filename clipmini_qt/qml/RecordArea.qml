import QtQuick
import QtQuick.Controls
import "Expand.js" as Snippets

// The gutter is a sibling of the rendered glyphs, never part of the document.
TextArea{
    id:field
    property bool snippets:false
    textFormat:TextEdit.PlainText
    property bool compactPage:false
    property int gapPercent:compactPage?138:158
    onGapPercentChanged:spaceDelay.restart()
    onLengthChanged:if(length===1)spaceDelay.restart()
    readonly property bool slim:compactPage||width<595
    onSlimChanged:spaceDelay.restart()
    property int entrySpace:compactPage?7:slim?11:6
    property bool showNumbers:true
    property bool showRules:slim
    onEntrySpaceChanged:spaceDelay.restart()
    property bool spacingBusy:false
    function spaceEntries(){
        if(!snippets||spacingBusy||inputMethodComposing||!visible)return
        spacingBusy=true
        try{backend.notebook.spaceEntries(textDocument,gapPercent,entrySpace)}finally{spacingBusy=false}
    }
    Timer{id:spaceDelay;interval:16;onTriggered:field.spaceEntries()}
    onVisibleChanged:if(visible)spaceDelay.restart()
    onInputMethodComposingChanged:if(!inputMethodComposing)spaceDelay.restart()
    Component.onCompleted:spaceDelay.restart()
    onLineCountChanged:spaceDelay.restart()
    leftPadding:!showNumbers?rightPadding:compactPage?25:slim?32:46
    rightPadding:snippets?25:compactPage?8:slim?12:22
    topPadding:compactPage?8:slim?11:17
    bottomPadding:12
    color:Theme.ink
    selectionColor:Theme.selected
    selectedTextColor:"white"
    Keys.onPressed:event=>{
        if(event.matches(StandardKey.Copy) && selectedText){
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
    readonly property var marks:{
        let result=[]
        if(!visible || !Window.window || !Window.window.visible || !width || !offsets.length)return result
        let scroll=viewport?viewport.contentY:0, limit=scroll+(viewport?viewport.height:height)
        let layout=entrySpace+gapPercent+leftPadding+contentHeight+width+font.pixelSize+preeditText.length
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
            let newline=text.indexOf("\n",offsets[i]), stop=newline<0?length:newline
            let end=positionToRectangle(Math.min(stop,length))
            result.push({num:i+1,pos:offsets[i],end:stop+1,
                         top:rect.y,h:rect.height,span:end.y-rect.y+end.height})
        }
        return result
    }
    Repeater{
        model:field.marks
        delegate:Item{
            required property var modelData
            id:mark
            objectName:"entryMark"+modelData.num
            y:modelData.top;width:field.leftPadding-3;height:modelData.span
            readonly property bool current:field.activeFocus && field.cursorPosition>=modelData.pos && field.cursorPosition<modelData.end
            Text{
                visible:field.showNumbers
                anchors.left:parent.left;anchors.leftMargin:0;width:parent.width-7;height:modelData.h
                horizontalAlignment:Text.AlignRight;verticalAlignment:Text.AlignVCenter
                text:field.slim?String(modelData.num):String(modelData.num).padStart(2,"0");font.family:"Consolas";font.pixelSize:11;minimumPixelSize:8;fontSizeMode:Text.HorizontalFit
                opacity:parent.current?1:.7;font.bold:parent.current;color:parent.current?Theme.accent:Theme.secondary
            }
            Rectangle{
                x:parent.width-4;y:4;width:3;height:Math.max(5,modelData.h-8);radius:1.5
                color:Theme.accent;visible:field.showNumbers&&parent.current
            }
            Rectangle{
                visible:field.showRules && modelData.num<field.offsets.length
                x:field.leftPadding;y:parent.height+Math.floor(field.entrySpace/2);height:1;width:Math.max(1,field.width-field.leftPadding-field.rightPadding)
                color:Theme.outline;opacity:.46
            }
            SwipeRail{
                id:toolsRail
                visible:field.snippets
                tag:"note"+mark.modelData.num
                surface:mark
                width:field.width-3;height:Math.min(38,mark.height+field.entrySpace)
                property string key:""
                function resolve(pos){
                    return backend.tools.lineKey(field.text.slice(0,pos).split("\n").length)
                }
                onPrepare:{
                    key=resolve(mark.modelData.pos)
                    pinned=backend.tools.rowPinned(key)
                    if(!key)backend.tools.message("多行旧记录请在正文中编辑")
                }
                onPin:if(key)backend.tools.arrangeRow(key,"","pin")
                onRemove:if(key)backend.tools.arrangeRow(key,"","remove")
                onDropped:(x,y)=>{
                    let other=field.marks.find(r=>mark.y+y>=r.top&&mark.y+y<r.top+r.span+field.entrySpace)
                    if(!other||other.num===mark.modelData.num)return
                    let a=resolve(mark.modelData.pos),b=resolve(other.pos)
                    if(a&&b)backend.tools.arrangeRow(a,b,"move")
                }
            }
            TapHandler{enabled:field.showNumbers;onTapped:{field.forceActiveFocus();field.select(modelData.pos,modelData.end-1)}}
        }
    }
}
