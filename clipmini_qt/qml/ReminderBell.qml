import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GlassButton {
    id: bell
    property bool opened: panel.visible
    property bool compact: false
    visible: backend.inbox.length>0
    text: compact ? "提醒 "+backend.inbox.length : "待处理提醒  "+backend.inbox.length
    accent: true
    onClicked:panel.open()
    Popup {
        id:panel
        parent:Overlay.overlay
        anchors.centerIn:parent
        width:Math.min(410,parent.width-24)
        height:Math.min(parent.height-28,80+backend.inbox.length*124)
        padding:14
        background:Rectangle {radius:22;color:Theme.sheet;border.color:Theme.stroke}
        Connections {target:backend;function onInboxChanged(){if(!backend.inbox.length)panel.close()}}
        ColumnLayout {
            anchors.fill:parent
            RowLayout {
                Label{text:"待处理提醒";font.bold:true;font.pixelSize:18;Layout.fillWidth:true;color:Theme.ink}
                GlassButton{text:"关闭";onClicked:panel.close()}
            }
            ListView {
                Layout.fillHeight:true;Layout.fillWidth:true;clip:true;spacing:7
                model:backend.inbox
                delegate:Rectangle {
                    required property var modelData
                    width:ListView.view.width;height:116;radius:16;color:Theme.card
                    ColumnLayout {
                        anchors.fill:parent;anchors.margins:10;spacing:4
                        Label{Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:16;color:Theme.ink}
                        Label{text:modelData.due+"  "+modelData.clock+" 截止";color:Theme.secondary;font.pixelSize:12}
                        RowLayout {
                            GlassButton{text:"已读";onClicked:backend.acknowledge(modelData.id,modelData.stamp)}
                            GlassButton{text:"10 分钟后";onClicked:backend.tools.snooze(modelData.id,10)}
                            Item{Layout.fillWidth:true}
                            GlassButton{text:"完成";accent:true;onClicked:backend.toggleTask(modelData.id)}
                        }
                    }
                }
            }
        }
    }
}
