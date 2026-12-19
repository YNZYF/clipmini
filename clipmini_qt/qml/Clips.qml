import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
ColumnLayout {
    id:root
    property var chosen:[]
    property var current:({})
    AssistantSheet{id:clipAssistant;fromClips:true}
    onVisibleChanged:if(!visible && clipAssistant.visible)clipAssistant.close()
    Connections{
        target:root.Window.window
        function onVisibleChanged(){if(!root.Window.window.visible && clipAssistant.visible)clipAssistant.close()}
    }
    RowLayout {
        TextField {id:query;Layout.fillWidth:true;placeholderText:"搜索内容或标签"}
        ComboBox {id:filter;model:["全部","文字","图片","链接","收藏"]}
        GlassButton{text:"撤回";onClicked:backend.undoAction("clips")}
    }
    RowLayout {
        visible:root.chosen.length>0
        Label{text:"已选 "+root.chosen.length;Layout.fillWidth:true}
        ComboBox{id:sep;model:["换行","空格","逗号","无分隔"]}
        GlassButton{text:"AI";enabled:!backend.assistant.busy;onClicked:clipAssistant.begin(root.chosen.join("\n"))}
        GlassButton{text:"拼接复制";onClicked:{backend.tools.join(root.chosen,["\n"," ","，",""][sep.currentIndex]);root.chosen=[]}}
        GlassButton{text:"删除";onClicked:remove.open()}
        GlassButton{text:"取消";onClicked:root.chosen=[]}
    }
    ListView {
        Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:7
        model:backend.clips.filter(c=>(filter.currentIndex===0||filter.currentText===c.category||(filter.currentIndex===4&&c.pinned))&&(c.text+" "+c.tags.join(" ")).toLowerCase().includes(query.text.toLowerCase()))
        delegate:Rectangle {
            required property var modelData
            width:ListView.view.width;height:modelData.image?100:79
            radius:16;color:Theme.card
            RowLayout {
                anchors.fill:parent;anchors.margins:8
                CheckBox{visible:!modelData.image;checked:root.chosen.includes(modelData.text);onClicked:root.chosen=checked?root.chosen.concat([modelData.text]):root.chosen.filter(t=>t!==modelData.text)}
                Image{visible:!!modelData.image;source:modelData.image;sourceSize.width:150;asynchronous:true;Layout.preferredWidth:68;Layout.fillHeight:true;fillMode:Image.PreserveAspectFit}
                Label{
                    Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight;color:Theme.ink
                    TapHandler{onTapped:{root.current=modelData;preview.open()}}
                }
                GlassButton{text:"复制";onClicked:backend.copyClip(modelData.text)}
                GlassButton{text:modelData.pinned?"取消置顶":"置顶";onClicked:backend.pinClip(modelData.text)}
                GlassButton{text:"•••";onClicked:{root.current=modelData;preview.open()}}
            }
        }
    }
    Dialog {
        id:preview;parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(510,parent.width-36);height:Math.min(450,parent.height-36);modal:true;title:"剪贴板"
        onOpened:tags.text=root.current.tags.join(",")
        ColumnLayout{
            anchors.fill:parent
            Image{visible:!!root.current.image;source:root.current.image||"";Layout.fillWidth:true;Layout.fillHeight:true;fillMode:Image.PreserveAspectFit}
            ScrollView{visible:!root.current.image;Layout.fillWidth:true;Layout.fillHeight:true;TextArea{text:root.current.text||"";textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;readOnly:true;selectByMouse:true}}
            RowLayout{
                TextField{id:tags;Layout.fillWidth:true;placeholderText:"多个标签用逗号分隔"}
                GlassButton{text:"保存标签";onClicked:{backend.tools.tag("clip",root.current.text,tags.text);preview.close()}}
            }
            Flow{
                Layout.fillWidth:true;spacing:6
                GlassButton{text:"AI 处理";visible:!root.current.image;enabled:!backend.assistant.busy;onClicked:{preview.close();clipAssistant.begin(root.current.text)}}
                GlassButton{text:"提取文字";visible:!!root.current.image;enabled:!backend.assistant.busy;onClicked:{preview.close();clipAssistant.begin("",11,root.current.text)}}
                GlassButton{text:"图片识别";visible:!!root.current.image;enabled:!backend.assistant.busy;onClicked:{preview.close();clipAssistant.begin("",10,root.current.text)}}
                GlassButton{text:"导出图片";visible:!!root.current.image;onClicked:save.open()}
                GlassButton{text:"转记录";visible:!root.current.image;onClicked:{backend.tools.transfer("notes",root.current.text);preview.close()}}
                GlassButton{text:"转待办";visible:!root.current.image;onClicked:{backend.tools.transfer("tasks",root.current.text);preview.close()}}
                GlassButton{text:"加入常用语";visible:!root.current.image;onClicked:{backend.tools.snippet("","","",root.current.text);preview.close()}}
                GlassButton{text:"粘贴";visible:backend.services.windows;onClicked:{preview.close();backend.services.paste(root.current.text)}}
                GlassButton{text:"删除";onClicked:{root.chosen=root.chosen.filter(t=>t!==root.current.text);backend.deleteClip(root.current.text);preview.close()}}
                GlassButton{text:"关闭";onClicked:preview.close()}
            }
        }
    }
    Dialog {
        id:remove;parent:Overlay.overlay;anchors.centerIn:parent
        title:"删除选中的剪贴板历史？";standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(backend.tools.batch(root.chosen,"删除剪贴"))root.chosen=[]
    }
    FileDialog{id:save;fileMode:FileDialog.SaveFile;defaultSuffix:"png";onAccepted:backend.tools.exportImage(root.current.text,selectedFile)}
}
