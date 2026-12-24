import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Item{
    id:zone
    required property var dataRow
    DropArea{
        id:drop;anchors.fill:parent
        onEntered:e=>{e.accepted=e.hasUrls && e.supportedActions & Qt.CopyAction}
        onDropped:e=>{
            if(backend.desktopPins.addLinks(zone.dataRow.id,e.urls)){e.accept(Qt.CopyAction);hint.text=""}
            else hint.text="重复、非本机路径或已满 100 项"
        }
    }
    ColumnLayout{
        anchors.fill:parent
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;text:drop.containsDrag?"松开以添加引用":hint.text||"拖入文件或文件夹 · 点击定位目录";color:Theme.secondary;font.pixelSize:12}
        Item{id:hint;property string text:"";visible:false}
        ListView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:4
            model:zone.dataRow.links||[]
            ScrollBar.vertical:ScrollBar{}
            delegate:Rectangle{
                required property var modelData
                required property int index
                id:linkRow;width:ListView.view.width-8;height:48;radius:9;color:Theme.field
                RowLayout{
                    anchors.fill:parent;anchors.margins:5
                    ColumnLayout{
                        Layout.fillWidth:true;spacing:2
                        Label{Layout.fillWidth:true;text:linkRow.modelData.name;textFormat:Text.PlainText;elide:Text.ElideMiddle;color:Theme.ink;font.pixelSize:14}
                        Label{Layout.fillWidth:true;text:linkRow.modelData.path;textFormat:Text.PlainText;elide:Text.ElideMiddle;color:Theme.secondary;font.pixelSize:11}
                        TapHandler{onTapped:if(!backend.desktopPins.linkAction(zone.dataRow.id,linkRow.index,false))hint.text="路径已失效，请重新拖入"}
                    }
                    PinAction{glyph:"close";text:"移除引用";onClicked:backend.desktopPins.linkAction(zone.dataRow.id,linkRow.index,true)}
                }
            }
        }
    }
}