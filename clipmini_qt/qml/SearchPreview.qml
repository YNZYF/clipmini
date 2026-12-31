import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup{
    id:panel;objectName:"searchPreview"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true;padding:16
    width:Math.min(620,parent.width-26);height:Math.min(495,parent.height-26)
    background:SheetSurface{radius:18}
    property var result:({})
    signal openResult(string kind,string key)
    function present(row,needle){
        if(!row)return
        result=row;body.text=backend.tools.resultPreview(row.kind,row.value,needle||"")
        if(!body.text)body.text="此内容为空或已移除，可返回搜索查看最新结果。"
        open()
    }
    onClosed:{body.clear();result=({})}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            Label{Layout.fillWidth:true;text:"预览 · "+(panel.result.kind||"");font.pixelSize:18;font.bold:true;color:Theme.ink}
            GlassButton{objectName:"searchPreviewClose";text:"关闭";Accessible.name:"关闭搜索预览";onClicked:panel.close()}
        }
        Label{Layout.fillWidth:true;text:panel.result.detail||"";textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:12}
        ScrollView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            TextArea{id:body;objectName:"searchPreviewBody";readOnly:true;selectByMouse:true;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;font.pixelSize:15;padding:12;color:Theme.ink;background:Rectangle{color:Theme.paper;radius:12}}
        }
        RowLayout{
            Label{text:"预览不会修改原内容";color:Theme.secondary;font.pixelSize:12;Layout.fillWidth:true}
            GlassButton{objectName:"searchPreviewCopy";text:"复制全文";visible:!["常用","剪贴板"].includes(panel.result.kind);onClicked:{const value=backend.tools.resultText(panel.result.kind,panel.result.value);if(value)backend.copyClip(value);else backend.tools.message("内容为空或已移除")}}
            GlassButton{objectName:"searchPreviewOpen";text:["常用","剪贴板"].includes(panel.result.kind)?"复制原内容":"打开原位置";accent:true;onClicked:{
                const r=panel.result;panel.close();panel.openResult(r.kind,r.value)
            }}
        }
    }
}
