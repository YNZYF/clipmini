import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Popup{
    id:rules;parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(470,parent.width-20);height:Math.min(460,parent.height-20);padding:16
    background:Rectangle{color:Theme.sheet;radius:20;border.color:Theme.stroke}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            Label{text:"剪贴板规则";font.bold:true;font.pixelSize:18;Layout.fillWidth:true;color:Theme.ink}
            GlassButton{text:"关闭";onClicked:rules.close()}
        }
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;text:"对新复制的文字生效，忽略优先。同一关键词再次保存会更新规则。";color:Theme.secondary}
        GlassField{id:keyword;Layout.fillWidth:true;placeholderText:"包含的关键词（不区分大小写）";maximumLength:80}
        RowLayout{
            GlassChoice{id:action;model:["添加标签","忽略"];Layout.preferredWidth:115}
            GlassField{id:tag;enabled:!action.currentIndex;Layout.fillWidth:true;placeholderText:"自动标签";maximumLength:24}
            GlassButton{text:"保存";accent:true;onClicked:{
                if(backend.tools.rule(keyword.text,tag.text,action.currentText)){keyword.clear();tag.clear();error.text=""}
                else error.text="请检查关键词与标签，最多 32 条规则"
            }}
        }
        Label{id:error;visible:!!text;color:Theme.warning}
        ListView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:6;model:backend.tools.rules
            delegate:RowLayout{
                required property var modelData
                width:ListView.view.width
                Label{Layout.fillWidth:true;text:modelData.keyword+"  →  "+(modelData.tag?"#"+modelData.tag:"忽略");textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.ink}
                GlassButton{text:"编辑";onClicked:{keyword.text=modelData.keyword;tag.text=modelData.tag;action.currentIndex=modelData.tag?0:1}}
                GlassButton{text:"删除";onClicked:backend.tools.rule(modelData.keyword,"","删除")}
            }
        }
    }
}
