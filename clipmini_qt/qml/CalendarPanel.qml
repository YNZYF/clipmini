import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Popup {
    id: cal
    parent:Overlay.overlay
    anchors.centerIn:parent
    width:Math.min(356,parent.width-20);height:390;padding:14
    property string initial:backend.day
    property string day:initial
    property var cells:[]
    signal selected(string value)
    onOpened:{day=initial;cells=backend.tools.calendar(day)}
    function move(delta){
        let parts=day.split("-")
        let dt=new Date(Date.UTC(Number(parts[0]),Number(parts[1])-1+delta,1))
        day=dt.toISOString().slice(0,10)
        cells=backend.tools.calendar(day)
    }
    background:SheetSurface{}
    ColumnLayout {
        anchors.fill:parent
        RowLayout {
            GlassButton{text:"‹";onClicked:cal.move(-1)}
            Label{Layout.fillWidth:true;horizontalAlignment:Text.AlignHCenter;text:cal.day.slice(0,7);font.bold:true}
            GlassButton{text:"›";onClicked:cal.move(1)}
        }
        GridLayout {
            Layout.fillWidth:true;columns:7;columnSpacing:2;rowSpacing:3
            Repeater {model:["一","二","三","四","五","六","日"];Label{required property string modelData;text:modelData;horizontalAlignment:Text.AlignHCenter;Layout.fillWidth:true}}
            Repeater {
                model:cal.cells
                delegate:Rectangle {
                    required property var modelData
                    objectName:"calendarDay-"+modelData.day
                    Layout.fillWidth:true;implicitHeight:39;radius:11
                    color:modelData.day===cal.initial?Theme.selected:Theme.card
                    opacity:modelData.day.slice(0,7)===cal.day.slice(0,7)?1:.45
                    Label {anchors.centerIn:parent;text:Number(modelData.day.slice(-2));color:parent.modelData.day===cal.initial?"white":Theme.ink}
                    Row {anchors.bottom:parent.bottom;anchors.bottomMargin:3;anchors.horizontalCenter:parent.horizontalCenter;spacing:4
                        Rectangle{width:5;height:5;radius:3;color:"#26bb98";visible:modelData.count>0}
                        Rectangle{width:5;height:5;radius:3;color:"#ee963d";visible:modelData.tasks>0}
                    }
                    TapHandler {onTapped:{cal.selected(modelData.day);cal.close()}}
                }
            }
        }
        RowLayout {Label{text:"绿点为记录，橙点为到期待办";color:Theme.secondary;font.pixelSize:11;Layout.fillWidth:true}
            GlassButton{text:"今天";onClicked:{cal.selected(backend.dateOffset(0));cal.close()}}
        }
    }
}
