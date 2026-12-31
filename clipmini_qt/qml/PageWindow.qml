import QtQuick
import "Expand.js" as Snippets
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window{
    id:sheet;objectName:"detachedSheet"
    WindowCorners{host:sheet;radius:21;animating:folding.running}
    required property var host
    required property string pageKey
    required property string day
    property var row:({})
    property bool tasks:row.kind==="tasks"
    property bool dirty:false
    property bool loading:false
    property bool ready:false
    property string warning:""
    signal dismissed()
    width:402;height:452;minimumWidth:compactBounds?175:330;minimumHeight:compactBounds?48:270
    readonly property bool compactBounds:folded || folding.amount<1
    flags:Qt.Tool|Qt.WindowStaysOnTopHint|Qt.FramelessWindowHint
    transientParent:null;color:"transparent";title:row.title||"独立页面"
    property int loadedRevision:-1
    function refresh(){
        if(!ready || dirty || loading)return
        let revision=backend.tools.sheetRevision()
        if(revision===loadedRevision)return
        loadedRevision=revision
        let next=backend.tools.sheet(pageKey,day)
        if(!next.kind){warning="原页已移除，请复制保留内容";return}
        loading=true;row=next
        if(!tasks && note.text!==next.text)note.text=next.text
        loading=false
    }
    function save(){
        if(!dirty)return true
        if(note.inputMethodComposing)return false
        if(!backend.tools.writeSheet(pageKey,day,row.revision,note.text)){
            warning="保存失败或其他窗口已修改。请复制草稿后重新载入。"
            return false
        }
        dirty=false;warning="";refresh();return true
    }
    property bool folded:false
    property int fullWidth:402
    property int fullHeight:452
    function fold(){
        if(!folded){
            if(!save())return
            if(!folding.running){fullWidth=width;fullHeight=height}
        }
        folded=!folded
        folding.play(!folded)
    }
    RevealMotion{
        id:folding;enterTime:Theme.slide;exitTime:Theme.bounce
        onAmountChanged:{
            sheet.width=Math.round(175+(sheet.fullWidth-175)*amount)
            sheet.height=Math.round(48+(sheet.fullHeight-48)*amount)
        }
        onArrived:shown=>sheet.settle()
    }
    function settle(){
        let a=backend.tools.screenAt(x+width/2,y+height/2)
        if(!a.w)return
        let nx=x,ny=y
        for(let w of host.windows){
            if(!w || w===sheet || !w.visible)continue
            if(ny<w.y+w.height+12 && ny+height>w.y-12){
                for(let v of [w.x+w.width+7,w.x-width-7,w.x])if(Math.abs(nx-v)<14)nx=v
            }
            if(nx<w.x+w.width+12 && nx+width>w.x-12){
                for(let v of [w.y+w.height+7,w.y-height-7,w.y])if(Math.abs(ny-v)<14)ny=v
            }
        }
        width=Math.min(width,a.w);height=Math.min(height,a.h)
        x=nx<a.x+14?a.x:nx>a.x+a.w-width-14?a.x+a.w-width:nx
        y=ny<a.y+14?a.y:ny>a.y+a.h-height-14?a.y+a.h-height:ny
    }
    function remember(){
        backend.tools.saveBounds(pageKey,x,y,compactBounds?fullWidth:width,compactBounds?fullHeight:height)
    }
    onXChanged:if(ready)placement.restart()
    onYChanged:if(ready)placement.restart()
    onWidthChanged:if(ready)placement.restart()
    onHeightChanged:if(ready)placement.restart()
    Timer{id:placement;interval:360;onTriggered:{sheet.settle();sheet.remember()}}
    Connections{target:backend.tools;function onTopologyChanged(){placement.restart()}}
    RowLayout{
        visible:sheet.folded;opacity:1-folding.amount;anchors.fill:parent;anchors.margins:6;z:3
        Label{
            Layout.fillWidth:true;Layout.fillHeight:true;text:"⠿  "+sheet.title;elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.ink;verticalAlignment:Text.AlignVCenter
            MouseArea{anchors.fill:parent;onPressed:sheet.startSystemMove()}
        }
        GlassButton{text:"展开";onClicked:sheet.fold()}
    }
    Component.onCompleted:{
        let b=backend.tools.sheetBounds(pageKey)
        if(b.w){width=b.w;height=b.h;x=b.x;y=b.y}
        else{x=host.x+44+host.windows.length*30;y=host.y+62+host.windows.length*30}
        ready=true;refresh();settle()
    }
    Connections{
        target:backend
        function onChanged(){sheet.refresh()}
        function onStatusChanged(){if(backend.status==="本机已保存")sheet.refresh()}
    }
    onClosing:event=>{if(!save()){event.accepted=false;return}remember();dismissed();destroy()}
    Timer{id:delay;interval:400;onTriggered:sheet.save()}
    Lens{anchors.fill:parent;radius:21}
    onVisibleChanged:if(visible && Theme.motion)entrance.restart()
    NumberAnimation{id:entrance;target:sheet;property:"opacity";from:.35;to:1;duration:Theme.bounce;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion){entrance.stop();sheet.opacity=1}}}
    ColumnLayout{
        visible:folding.amount>.32;enabled:!sheet.folded
        opacity:Math.max(0,(folding.amount-.32)/.68)
        x:13;y:13;width:(sheet.compactBounds?sheet.fullWidth:sheet.width)-26
        height:(sheet.compactBounds?sheet.fullHeight:sheet.height)-26;spacing:8
        RowLayout{
            Label{
                Layout.fillWidth:true;Layout.preferredHeight:36;color:Theme.ink;textFormat:Text.PlainText
                text:"⠿  "+sheet.title;elide:Text.ElideRight;font.bold:true
                MouseArea{anchors.fill:parent;cursorShape:Qt.OpenHandCursor;onPressed:sheet.startSystemMove()}
            }
ActionShelf{label:"窗口操作"
            GlassButton{text:"折叠";onClicked:sheet.fold()}
            GlassButton{text:"主窗";onClicked:if(sheet.save()){sheet.host.restoreMain();backend.selectPage(sheet.pageKey);if(!sheet.tasks)backend.tools.goDay(sheet.day);sheet.host.section="workspace"}}
}
            GlassButton{text:"关闭";onClicked:sheet.close()}
        }
        Label{visible:!sheet.tasks;text:sheet.day+(sheet.dirty?" · 待保存":" · 已保存");color:Theme.secondary}
        ZoomPane{
            id:detachedZoom;objectName:"detachedSectionZoom"
            Layout.fillWidth:true;Layout.fillHeight:true
            section:sheet.tasks?"detached-tasks":"detached-notes"
            ScrollView{id:entryScroll;
                visible:!sheet.tasks;Layout.fillHeight:true;Layout.fillWidth:true;clip:true
                RecordArea{viewport:entryScroll.contentItem;
                    snippets:true
                    id:note;objectName:"separateEditor";color:Theme.ink;textFormat:TextEdit.PlainText
                    selectByMouse:true;padding:12;wrapMode:TextEdit.Wrap;font.pixelSize:backend.tools.prefs.journal_size
                    gapPercent:backend.tools.prefs.journal_gap;entrySpace:backend.tools.prefs.journal_space
                    showNumbers:backend.tools.prefs.journal_numbers;showRules:backend.tools.prefs.journal_rules
                    background:RecordTimeline{targetEditor:note;paperColor:Theme.paper}
                    onTextChanged:if(sheet.ready && !sheet.loading && !sheet.tasks){sheet.dirty=true;delay.restart()}
                    onInputMethodComposingChanged:if(!inputMethodComposing && sheet.dirty)delay.restart()
                }
            }
            GlassField{
                id:quick
                Keys.onPressed:event=>Snippets.expand(quick,event,false)
                visible:sheet.tasks;Layout.fillWidth:true;placeholderText:"输入待办，回车添加";maximumLength:500
                onAccepted:if(backend.tools.sheetTask(sheet.pageKey,text))clear()
            }
            ListView{
                visible:sheet.tasks;Layout.fillHeight:true;Layout.fillWidth:true;clip:true;model:sheet.row.rows||[]
                spacing:5
                delegate:TaskPaperRow{
                    required property var modelData
                    required property int index
                    objectName:"detachedTaskPaperRow"+modelData.id
                    rowIndex:index;done:!!modelData.completed;hovered:hover.hovered
                    height:Math.max(43,line.implicitHeight+10)
                    width:ListView.view.width
                    HoverHandler{id:hover}
                    RowLayout{
                    id:line;anchors.fill:parent;anchors.leftMargin:10;anchors.rightMargin:7;anchors.bottomMargin:4
                    GlassCheck{checked:!!modelData.completed;onClicked:backend.toggleTask(modelData.id)}
                    Label{text:modelData.text;textFormat:Text.PlainText;wrapMode:Text.Wrap;Layout.fillWidth:true;color:modelData.completed?Theme.secondary:Theme.ink;font.strikeout:!!modelData.completed}
                    Label{text:modelData.due;color:Theme.secondary}
                    PinDrag{pinKind:"task";key:modelData.id;Layout.preferredWidth:30}
                    }
                }
            }
        }
        Label{visible:!!text;text:sheet.warning;Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.warning}
        RowLayout{
            visible:!!sheet.warning
            GlassButton{text:"复制草稿";onClicked:backend.copyClip(note.text)}
            GlassButton{text:"重试";onClicked:sheet.save()}
            GlassButton{text:"放弃本次编辑";onClicked:discard.open()}
        }
    }
    GlassDialog{id:discard;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"放弃本次编辑并重新载入？";standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:{delay.stop();sheet.dirty=false;sheet.loadedRevision=-1;sheet.warning="";sheet.refresh()}}
    MouseArea{visible:!sheet.compactBounds;anchors.right:parent.right;anchors.bottom:parent.bottom;width:16;height:16;cursorShape:Qt.SizeFDiagCursor;onPressed:sheet.startSystemResize(Qt.RightEdge|Qt.BottomEdge)}
}
