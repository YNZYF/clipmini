import QtQuick
import "Expand.js" as Snippets
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window{
    id:sheet;objectName:"detachedSheet"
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
    width:402;height:452;minimumWidth:330;minimumHeight:270
    flags:Qt.Tool|Qt.WindowStaysOnTopHint|Qt.FramelessWindowHint
    transientParent:null;color:"transparent";title:row.title||"独立页面"
    function refresh(){
        if(!ready || dirty || loading)return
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
    Component.onCompleted:{ready=true;refresh()}
    Connections{
        target:backend
        function onChanged(){sheet.refresh()}
        function onStatusChanged(){if(backend.status==="本机已保存")sheet.refresh()}
    }
    onClosing:event=>{if(!save()){event.accepted=false;return}dismissed();destroy()}
    Timer{id:delay;interval:400;onTriggered:sheet.save()}
    Lens{anchors.fill:parent;radius:21}
    ColumnLayout{
        anchors.fill:parent;anchors.margins:13;spacing:8
        RowLayout{
            Label{
                Layout.fillWidth:true;Layout.preferredHeight:36;color:Theme.ink;textFormat:Text.PlainText
                text:"⠿  "+sheet.title;elide:Text.ElideRight;font.bold:true
                MouseArea{anchors.fill:parent;cursorShape:Qt.OpenHandCursor;onPressed:sheet.startSystemMove()}
            }
            GlassButton{text:"主窗";onClicked:if(sheet.save()){sheet.host.restoreMain();backend.selectPage(sheet.pageKey);if(!sheet.tasks)backend.tools.goDay(sheet.day);sheet.host.section="workspace"}}
            GlassButton{text:"关闭";onClicked:sheet.close()}
        }
        Label{visible:!sheet.tasks;text:sheet.day+(sheet.dirty?" · 待保存":" · 已保存");color:Theme.secondary}
        ScrollView{
            visible:!sheet.tasks;Layout.fillHeight:true;Layout.fillWidth:true;clip:true
            TextArea{
                Keys.onPressed:event=>Snippets.expand(note,event,true)
                id:note;objectName:"separateEditor";color:Theme.ink;textFormat:TextEdit.PlainText
                selectByMouse:true;padding:12;wrapMode:TextEdit.Wrap;font.pixelSize:16
                background:Rectangle{color:Theme.paper;radius:15}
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
            delegate:RowLayout{
                required property var modelData
                width:ListView.view.width
                CheckBox{checked:!!modelData.completed;onClicked:backend.toggleTask(modelData.id)}
                Label{text:modelData.text;textFormat:Text.PlainText;wrapMode:Text.Wrap;Layout.fillWidth:true;color:Theme.ink;font.strikeout:!!modelData.completed}
                Label{text:modelData.due;color:Theme.secondary}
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
    Dialog{id:discard;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"放弃本次编辑并重新载入？";standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:{delay.stop();sheet.dirty=false;sheet.warning="";sheet.refresh()}}
    MouseArea{anchors.right:parent.right;anchors.bottom:parent.bottom;width:16;height:16;cursorShape:Qt.SizeFDiagCursor;onPressed:sheet.startSystemResize(Qt.RightEdge|Qt.BottomEdge)}
}
