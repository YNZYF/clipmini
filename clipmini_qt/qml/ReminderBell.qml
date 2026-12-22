import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GlassButton {
    id: bell
    objectName:compact?"floatAgenda":"mainAgenda"
    property bool opened: panel.visible
    property bool compact: false
    readonly property int pending:backend.inbox.length
    text: !pending?"日程":compact ? "提醒 "+backend.inbox.length : "待处理提醒  "+backend.inbox.length
    accent: pending>0
    onClicked:{panel.reminders=!!pending;panel.open()}
    Popup {
        id:panel
        property bool reminders:false
        property var rows:[]
        function refresh(){
            if(!visible)return
            if(reminders && !bell.pending)reminders=false
            rows=reminders?backend.inbox:backend.agenda()
        }
        onOpened:refresh()
        onClosed:rows=[]
        onRemindersChanged:refresh()
        parent:Overlay.overlay
        anchors.centerIn:parent
        width:Math.min(410,parent.width-24)
        height:Math.min(parent.height-28,Math.max(212,110+panel.rows.length*124))
        padding:14
        background:SheetSurface{radius:22}
        transformOrigin:Item.Top
        enter:Transition{
            NumberAnimation{property:"scale";from:Theme.bellScale;to:1;duration:Theme.island;easing.type:Easing.OutBack;easing.overshoot:Theme.islandSpring}
            NumberAnimation{property:"opacity";from:0;to:1;duration:Theme.duration;easing.type:Easing.OutCubic}
        }
        Connections {target:backend;function onInboxChanged(){panel.refresh()}}
        ColumnLayout {
            anchors.fill:parent
            RowLayout {
                GlassButton{text:"日程";accent:!panel.reminders;onClicked:panel.reminders=false}
                GlassButton{text:"提醒 "+bell.pending;enabled:bell.pending>0;accent:panel.reminders;onClicked:panel.reminders=true}
                Item{Layout.fillWidth:true}
                GlassButton{text:"撤回";onClicked:backend.undoAction()}
                GlassButton{text:"关闭";onClicked:panel.close()}
            }
            Label{visible:!panel.reminders;text:"所有页面 · 逾期、今天和未来 7 天";color:Theme.secondary;font.pixelSize:12}
            ListView {
                Layout.fillHeight:true;Layout.fillWidth:true;clip:true;spacing:7
                model:panel.rows
                Label{visible:!panel.rows.length;anchors.centerIn:parent;text:"近期没有排期";color:Theme.secondary}
                delegate:Rectangle {
                    required property var modelData
                    width:ListView.view.width;height:116;radius:16;color:"transparent";EntryRule{}
                    ColumnLayout {
                        anchors.fill:parent;anchors.margins:10;spacing:4
                        Label{Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:16;color:Theme.ink}
                        Label{Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText
                            text:modelData.stamp?modelData.due+"  "+modelData.clock+" 截止":
                                modelData.dateLabel+"   "+modelData.clock+"  ·  "+modelData.pageTitle
                            color:modelData.late?Theme.warning:Theme.secondary;font.pixelSize:12}
                        RowLayout {
                            GlassButton{visible:!!modelData.stamp;text:"已读";onClicked:backend.acknowledge(modelData.id,modelData.stamp)}
                            GlassButton{visible:!!modelData.stamp;text:"5 分钟后";onClicked:backend.tools.snooze(modelData.id,5)}
                            GlassButton{visible:!modelData.stamp;text:"改明天";enabled:modelData.due!==backend.dateOffset(1);onClicked:backend.tools.moveDue(modelData.id,backend.dateOffset(1))}
                            Item{Layout.fillWidth:true}
                            GlassButton{text:"完成";accent:true;onClicked:backend.toggleTask(modelData.id)}
                        }
                    }
                }
            }
        }
    }
}
