import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: alarm
    objectName:"alarmWindow"
    transientParent:null
    flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    color:"transparent"
    readonly property var rows:backend.inbox
    visible:rows.length>0
    property real reveal:visible?1:0
    Behavior on reveal{enabled:alarm.visible && Theme.motion;NumberAnimation{duration:Theme.island;easing.type:Easing.OutBack;easing.overshoot:Theme.islandSpring}}
    readonly property real fullWidth:Math.min(390,screen.width)
    readonly property real fullHeight:Math.min(410,64+rows.length*116)
    width:Math.round(160+(fullWidth-160)*reveal)
    height:Math.round(44+(fullHeight-44)*reveal)
    x:screen.virtualX+Math.round((screen.width-width)/2)
    y:screen.virtualY+38
    onClosing:event=>event.accepted=false
    WindowCorners{host:alarm;radius:29;animating:alarm.reveal!==1}
    FrostPane{
        useSystem:alarm.reveal===1
        anchors.fill:parent
        radius:22+7*alarm.reveal;clip:true
        Label{anchors.centerIn:parent;color:Theme.ink;text:"待办提醒";opacity:Math.max(0,1-2*alarm.reveal)}
        ColumnLayout{
            x:12;y:12;width:alarm.fullWidth-24;height:alarm.fullHeight-24;spacing:8
            opacity:Math.min(1,Math.max(0,(alarm.reveal-.45)/.55))
            enabled:opacity>.7
            RowLayout{
                Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:"待办提醒  ·  "+alarm.rows.length;font.bold:true;font.pixelSize:17;color:Theme.ink}
                Label{text:"Lenny 轻记";color:Theme.secondary}
                DragHandler{target:null;onActiveChanged:if(active)alarm.startSystemMove()}
            }
            ListView{
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:6
                model:alarm.rows
                ScrollBar.vertical:ScrollBar{}
                delegate:Rectangle{
                    required property var modelData
                    width:ListView.view.width;height:110;radius:14;color:"transparent";EntryRule{}
                    ColumnLayout{
                        anchors.fill:parent;anchors.margins:10;spacing:3
                        Label{Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:17;color:Theme.ink}
                        Label{text:modelData.due+"  "+modelData.clock+" 截止";color:Theme.secondary;font.pixelSize:12}
                        RowLayout{
                            GlassButton{objectName:"alarmSnooze";text:"5 分后";onClicked:backend.tools.snooze(modelData.id,5)}
                            GlassButton{objectName:"alarmRead";text:"知道了";onClicked:backend.acknowledge(modelData.id,modelData.stamp)}
                            Item{Layout.fillWidth:true}
                            GlassButton{objectName:"alarmDone";text:"完成";accent:true;onClicked:backend.toggleTask(modelData.id)}
                        }
                    }
                }
            }
        }
    }
}
