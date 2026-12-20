import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup{
    id:panel
    objectName:"relations"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(510,parent.width-20);height:Math.min(475,parent.height-24);padding:14
    property var entry:({})
    property bool browsing:false
    signal navigate(string key)
    function begin(row){entry=row;browsing=false;search.clear();tags.text=row.tags.join(",");open();refresh()}
    function refresh(){notes.model=backend.tools.relations(entry.id,browsing,search.text)}
    onClosed:{delay.stop();notes.model=[];entry={}}
    Timer{id:delay;interval:160;onTriggered:if(panel.visible)panel.refresh()}
    background:Rectangle{radius:20;color:Theme.sheet;border.color:Theme.stroke}
    ColumnLayout{
        anchors.fill:parent;spacing:Theme.gap
        RowLayout{
            Label{text:"记录关联";color:Theme.ink;font.bold:true;font.pixelSize:17;Layout.fillWidth:true}
            GlassButton{text:"转待办";onClicked:{backend.tools.transfer("tasks",panel.entry.text);panel.close()}}
            GlassButton{text:"关闭";onClicked:panel.close()}
        }
        Label{Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.secondary;text:(panel.entry.text||"").replace(/\s+/g," ")}
        RowLayout{
            GlassField{id:tags;Layout.fillWidth:true;placeholderText:"标签，用逗号分隔";maximumLength:300}
            GlassButton{text:"保存标签";accent:true;onClicked:{backend.tools.tag("note",panel.entry.id,tags.text);panel.refresh()}}
        }
        Label{text:"点击标签快速筛选其他记录";visible:tokens.count>0;color:Theme.secondary;font.pixelSize:11}
        ListView{
            id:tokens;clip:true;orientation:ListView.Horizontal;spacing:6
            Layout.fillWidth:true;Layout.preferredHeight:36;visible:count>0
            model:Array.from(new Set(tags.text.split(/[,，]/).map(s=>s.trim().replace(/^#+/,"")).filter(Boolean)))
            delegate:GlassButton{
                required property string modelData
                text:"#"+modelData
                onClicked:{panel.browsing=true;search.text=text;panel.refresh()}
            }
        }
        RowLayout{
            GlassButton{text:"已关联";accent:!panel.browsing;onClicked:{panel.browsing=false;panel.refresh()}}
            GlassButton{text:"添加关联";accent:panel.browsing;onClicked:{panel.browsing=true;panel.refresh()}}
            GlassField{id:search;placeholderText:"关键词或标签";Layout.fillWidth:true;onTextEdited:delay.restart()}
        }
        ListView{
            id:notes;Layout.fillHeight:true;Layout.fillWidth:true;clip:true;spacing:6
            Label{visible:!notes.count;anchors.centerIn:parent;text:panel.browsing?"没有匹配记录":"点「添加关联」连接另一条记录";color:Theme.secondary}
            delegate:Rectangle{
                required property var modelData
                width:notes.width;height:68;radius:Theme.radius;color:Theme.card
                RowLayout{
                    anchors.fill:parent;anchors.margins:8
                    ColumnLayout{
                        Layout.fillWidth:true
                        Label{text:modelData.detail;textFormat:Text.PlainText;color:Theme.secondary;font.pixelSize:11;Layout.fillWidth:true;elide:Text.ElideRight}
                        Label{text:modelData.text;textFormat:Text.PlainText;color:Theme.ink;Layout.fillWidth:true;elide:Text.ElideRight}
                    }
                    GlassButton{visible:!panel.browsing;text:"打开";onClicked:{let key=modelData.id;panel.close();panel.navigate(key)}}
                    GlassButton{text:panel.browsing?"关联":"解除";onClicked:{
                        if(backend.tools.linkNotes(panel.entry.id,modelData.id,panel.browsing)){
                            panel.browsing=false;search.clear();panel.refresh()
                        }
                    }}
                }
            }
        }
        Label{text:"双向关联仅保存在本机，记录标签随记录同步";color:Theme.secondary;font.pixelSize:11}
    }
}
