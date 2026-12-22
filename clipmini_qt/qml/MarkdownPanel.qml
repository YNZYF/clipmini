import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id:panel
    property var field
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(680,parent.width-24);height:Math.min(610,parent.height-26)
    background:SheetSurface{}
    function mark(prefix,suffix){
        if(!visible)return
        let begin=field.selectionStart, end=field.selectionEnd
        if(!suffix && begin>0)begin=field.text.lastIndexOf("\n",begin-1)+1
        close()
        field.forceActiveFocus()
        if(suffix)field.insert(end,suffix)
        field.insert(begin,prefix)
        field.select(begin+prefix.length,end+prefix.length)
        backend.editNote(field.text)
    }
    ColumnLayout{
        anchors.fill:parent
        RowLayout{
            Label{text:"Markdown 预览";font.bold:true;color:Theme.ink;Layout.fillWidth:true}
            GlassButton{text:"返回编辑";onClicked:panel.close()}
        }
        ScrollView{
            clip:true;Layout.fillWidth:true;Layout.fillHeight:true
            TextArea{
                readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;padding:16
                textFormat:TextEdit.RichText
                Keys.onPressed:event=>{
                    if(event.matches(StandardKey.Copy) && selectedText){
                        backend.copyPlain(selectedText)
                        event.accepted=true
                    }
                }
                text:panel.visible?backend.tools.markdown(panel.field.text):""
                color:Theme.ink;background:Rectangle{radius:16;color:Theme.paper}
            }
        }
        Flow{
            Layout.fillWidth:true;spacing:6
            GlassButton{text:"标题";onClicked:panel.mark("## ","")}
            GlassButton{text:"加粗";onClicked:panel.mark("**","**")}
            GlassButton{text:"列表";onClicked:panel.mark("- ","")}
            GlassButton{text:"引用";onClicked:panel.mark("> ","")}
            GlassButton{text:"代码";onClicked:panel.mark("`","`")}
        }
    }
}
