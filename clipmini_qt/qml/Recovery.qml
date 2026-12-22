import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:root
    property var item:null
    property string feedback:""
    function refresh(){ list.model=backend.tools.versions(query.text.trim());item=null }
    onVisibleChanged:if(visible)refresh()
    RowLayout{
        GlassField{id:query;Layout.fillWidth:true;placeholderText:"搜索版本、已删除待办、日期或页面";onTextEdited:delay.restart()
            Timer{id:delay;interval:180;onTriggered:root.refresh()}}
        GlassButton{text:"刷新";onClicked:root.refresh()}
    }
    Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;text:"仅保存在本机 · 最近 30 天，最多 300 项。恢复会新增副本，已开启同步时副本会同步。"}
    ListView{
        id:list;objectName:"versionList";Layout.fillHeight:true;Layout.fillWidth:true;spacing:6;clip:true
        visible:!root.item
        Label{anchors.centerIn:parent;visible:list.count===0;text:"暂无匹配的历史版本";color:Theme.secondary}
        delegate:Rectangle{
            required property var modelData
            width:ListView.view.width;height:82;radius:16;color:"transparent"
            EntryRule{}
            HoverHandler{id:hover}
            ColumnLayout{
                anchors.fill:parent;anchors.margins:12
                RowLayout{
                    Label{text:modelData.kind;color:Theme.accent;font.bold:true}
                    Label{text:modelData.title+"  "+modelData.day;Layout.fillWidth:true;textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary}
                    Label{text:modelData.stamp;color:Theme.hint;font.pixelSize:11}
                }
                Label{text:modelData.excerpt;maximumLineCount:1;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.ink}
            }
            TapHandler{onTapped:{root.item=modelData;preview.text=backend.tools.versionText(modelData.uid);root.feedback=""}}
        }
    }
    ScrollView{id:entryScroll;
        visible:!!root.item;clip:true;Layout.fillHeight:true;Layout.fillWidth:true
        RecordArea{viewport:entryScroll.contentItem;id:preview;readOnly:true;selectByMouse:true;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;color:Theme.ink;padding:14
            background:Rectangle{color:Theme.paper;radius:16}}
    }
    RowLayout{
        visible:!!root.item
        GlassButton{text:"返回";onClicked:root.item=null}
        Item{Layout.fillWidth:true}
        GlassButton{text:"永久删除";onClicked:remove.open()}
        GlassButton{text:"恢复副本";accent:true;onClicked:{
            if(backend.tools.recover(root.item.uid))root.refresh()
            else root.feedback="无法恢复，请刷新后重试"
        }}
    }
    Label{visible:!!text;text:root.feedback;color:Theme.warning}
    GlassDialog{id:remove;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"永久删除这一条本机历史？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(root.item && backend.tools.purgeVersion(root.item.uid))root.refresh();else root.feedback="删除失败"}
}
