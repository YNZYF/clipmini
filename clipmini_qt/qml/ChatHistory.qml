import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id:history
    property var chat:backend.assistant.chat
    property string selected:""
    property string error:""
    objectName:"chatHistory"
    property bool reading:false
    property var contextRows:[]
    readonly property bool current:contextRows.length>0
    function inspect(rows){
        if(!rows.length)return
        contextRows=rows
        open()
    }
    signal resume(string answer)
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(500,parent.width-32);height:Math.min(535,parent.height-44);padding:14
    background:Rectangle{radius:20;color:Theme.sheet;border.color:Theme.stroke}
    function refresh(){list.model=chat.search(search.text)}
    onOpened:{error="";reading=current;search.clear();if(current)transcript.positionViewAtBeginning();else refresh()}
    onClosed:{confirm.close();list.model=[];search.clear();reading=false;contextRows=[]}
    ColumnLayout{
        anchors.fill:parent;spacing:8
        RowLayout{
            Label{Layout.fillWidth:true;text:history.current?"追问上下文":history.reading?"对话详情":"本机历史";font.bold:true;font.pixelSize:18}
            GlassButton{visible:!history.reading;text:"清空全部";enabled:list.count>0;onClicked:{history.selected="";confirm.open()}}
            GlassButton{visible:history.reading && !history.current;text:"返回";onClicked:history.reading=false}
            GlassButton{text:"关闭";onClicked:history.close()}
        }
        GlassField{id:search;visible:!history.reading;Layout.fillWidth:true;placeholderText:"搜索原文、回复或模型";onTextEdited:delay.restart()
            Timer{id:delay;interval:160;onTriggered:if(history.visible)history.refresh()}}
        ListView{
            id:list;visible:!history.reading;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:7
            Label{visible:list.count===0;anchors.centerIn:parent;text:"没有匹配的对话";color:Theme.secondary}
            delegate:Rectangle{
                required property var modelData
                width:ListView.view.width;height:83;radius:15;color:Theme.card
                RowLayout{
                    anchors.fill:parent;anchors.margins:9
                    ColumnLayout{
                        Layout.fillWidth:true
                        Label{Layout.fillWidth:true;text:modelData.kind+" · "+modelData.stamp;elide:Text.ElideRight;color:Theme.accent;font.pixelSize:12;textFormat:Text.PlainText}
                        Label{Layout.fillWidth:true;text:modelData.title.replace(/\s+/g," ");elide:Text.ElideRight;textFormat:Text.PlainText}
                        Label{Layout.fillWidth:true;text:modelData.model;color:Theme.secondary;font.pixelSize:11;elide:Text.ElideRight;textFormat:Text.PlainText}
                    }
                    GlassButton{text:"查看";onClicked:{
                        if(history.chat.restore(modelData.key)){
                            history.reading=true
                            transcript.positionViewAtBeginning()
                        }else history.error="无法读取这条对话"
                    }}
                    GlassButton{text:"删除";onClicked:{history.selected=modelData.key;confirm.open()}}
                }
            }
        }
        ListView{
            id:transcript;visible:history.reading;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:10
            model:history.current?history.contextRows:history.reading?history.chat.messages:[]
            delegate:TextArea{
                required property var modelData
                width:ListView.view.width;textFormat:TextEdit.PlainText;readOnly:true;selectByMouse:true
                wrapMode:TextEdit.Wrap;padding:11;color:Theme.ink
                text:(modelData.role==="user"?"我    ":"AI    ")+modelData.content
                background:Rectangle{radius:13;color:modelData.role==="user"?Theme.button:Theme.paper}
            }
        }
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:history.error?Theme.warning:Theme.secondary;font.pixelSize:12
            text:history.error||(history.current?"下次追问会附带以上文字，不含原图。":history.reading?"继续时使用当前模型，发送前请核对接口。":"仅本机 · 最多 100 个对话 · 不保存原图")}
        GlassButton{visible:history.reading && !history.current && backend.assistant.configured;text:"打开结果并继续";accent:true;Layout.fillWidth:true
            onClicked:{let rows=history.chat.messages;if(rows.length){history.resume(rows[rows.length-1].content);history.close()}}}
    }
    Dialog{id:confirm;parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        title:history.selected?"删除这条对话？":"清空所有本机 AI 对话？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:{if(!history.chat.remove(history.selected))history.error="删除失败";history.refresh()}
    }
}
