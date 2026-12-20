import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup{
    id:panel
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(416,parent.width-26);height:Math.min(444,parent.height-36)
    padding:16
    property string error:""
    function refresh(){rows.model=backend.assistant.usage.summary([1,7,30,0][period.currentIndex])}
    onOpened:{error="";refresh()}
    background:Rectangle{color:Theme.sheet;radius:20;border.color:Theme.stroke}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            Label{text:"AI 用量";font.bold:true;font.pixelSize:18;Layout.fillWidth:true}
            GlassButton{text:"关闭";onClicked:panel.close()}
        }
        GlassChoice{id:period;Layout.fillWidth:true;model:["今天","近 7 天","近 30 天","全部"];onActivated:panel.refresh()}
        ListView{
            id:rows;Layout.fillHeight:true;Layout.fillWidth:true;clip:true;spacing:7
            Label{anchors.centerIn:parent;visible:!rows.count;text:"该时段还没有调用记录";color:Theme.secondary}
            delegate:Rectangle{
                required property var modelData
                width:ListView.view.width;height:82;color:Theme.card;radius:15
                ColumnLayout{
                    anchors.fill:parent;anchors.margins:10
                    Label{text:modelData.model;font.bold:true;elide:Text.ElideRight;Layout.fillWidth:true;textFormat:Text.PlainText}
                    Label{text:modelData.calls+" 次成功调用   ·   "+modelData.tokens+" Token";color:Theme.accent}
                    Label{text:modelData.missing+" 次未返回用量";color:Theme.secondary;font.pixelSize:11}
                }
            }
        }
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:panel.error?Theme.warning:Theme.secondary
            text:panel.error||"按模型名称汇总成功响应，含连接测试。仅累计接口报告的 Token，计费请查看服务商账单。"}
        GlassButton{text:"清空全部统计";onClicked:confirm.open()}
    }
    Dialog{id:confirm;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"清空所有用量统计？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:{if(!backend.assistant.usage.clear())panel.error="清空失败";panel.refresh()}}
}
