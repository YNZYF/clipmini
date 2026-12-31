import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GlassButton {
    id: bell
    objectName:compact?"floatAgenda":"mainAgenda"
    property bool opened: panel.visible
    property bool compact: false
    implicitHeight:compact?29:33;padding:compact?6:9;font.pixelSize:compact?12:13
    readonly property int pending:backend.inbox.length
    text: !pending?"日程":compact ? "提醒 "+pending : "待处理提醒  "+pending
    accent: pending>0
    onClicked:{panel.reminders=!!pending;panel.open()}
    Popup {
        id:panel
        property bool reminders:false
        property var rows:[]
        function refresh(){
            if(!visible)return
            if(reminders && !bell.pending)reminders=false
            let data=reminders?backend.inbox:backend.agenda()
            rows=data.map((r,i)=>Object.assign({},r,{firstDay:i===0||data[i-1].due!==r.due}))
        }
        onOpened:refresh()
        onClosed:rows=[]
        onRemindersChanged:refresh()
        parent:Overlay.overlay
        anchors.centerIn:parent
        width:Math.min(460,parent.width-24)
        height:Math.min(parent.height-28,Math.max(212,104+panel.rows.reduce((n,r)=>n+92+(r.firstDay?34:0),0)))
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
            Label{visible:!panel.reminders;text:"所有页面 · 逾期、今天和未来 7 天";color:bell.localColors.secondary;font.pixelSize:12}
            ListView {
                Layout.fillHeight:true;Layout.fillWidth:true;clip:true;spacing:0
                model:panel.rows
                Label{visible:!panel.rows.length;anchors.centerIn:parent;text:"近期没有排期";color:bell.localColors.secondary}
                delegate:Item {
                    id:node
                    required property int index
                    required property var modelData
                    readonly property color ink:modelData.late?bell.localColors.warning:bell.localColors.accent
                    readonly property int header:modelData.firstDay?34:0
                    width:ListView.view.width;height:header+92
                    Rectangle{x:9;y:node.index?0:17;width:2;height:node.height-y;color:bell.localColors.outline}
                    Rectangle{x:3;y:10;visible:node.modelData.firstDay;width:14;height:14;radius:7;color:bell.localColors.sheet;border.width:3;border.color:node.ink}
                    Label{x:29;y:5;visible:node.modelData.firstDay;font.pixelSize:15;font.bold:true;color:node.ink
                        text:(node.modelData.due===backend.dateOffset(0)?"今天   ":node.modelData.due===backend.dateOffset(1)?"明天   ":"")+(node.modelData.due||node.modelData.dateLabel||"提醒")}
                    Rectangle{x:10;y:node.header+25;width:18;height:1;color:bell.localColors.outline}
                    Rectangle{x:7;y:node.header+22;width:7;height:7;radius:4;color:node.ink}
                    Rectangle{x:28;y:node.header;width:node.width-30;height:85;radius:14;color:bell.localColors.field}
                    ColumnLayout {
                        x:39;y:node.header+6;width:node.width-52;height:72;spacing:1
                        Label{Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText
                            text:(modelData.clock||"全天")+(modelData.late?"  ·  已逾期":"")+(modelData.pageTitle?"    "+modelData.pageTitle:"")
                            color:node.ink;font.pixelSize:12;font.weight:Font.DemiBold}
                        Label{Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:15;color:bell.localColors.ink
                            HoverHandler{id:inspectTask}
                            ToolTip.visible:inspectTask.hovered;ToolTip.text:text}
                        RowLayout {
                            GlassButton{quiet:true;visible:!!modelData.stamp;text:"已读";onClicked:backend.acknowledge(modelData.id,modelData.stamp)}
                            GlassButton{quiet:true;visible:!!modelData.stamp;text:"5 分钟后";onClicked:backend.tools.snooze(modelData.id,5)}
                            GlassButton{quiet:true;visible:!modelData.stamp;text:"改明天";enabled:modelData.due!==backend.dateOffset(1);onClicked:backend.tools.moveDue(modelData.id,backend.dateOffset(1))}
                            Item{Layout.fillWidth:true}
                            GlassButton{text:"完成";implicitHeight:26;padding:5;font.pixelSize:12;accent:true;onClicked:backend.toggleTask(modelData.id)}
                        }
                    }
                }
            }
        }
    }
}
