import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Popup{
    id:panel;objectName:"workReports"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true;padding:16
    width:Math.min(620,parent.width-26);height:Math.min(530,parent.height-26)
    background:SheetSurface{}
    property string day:""
    function openDay(value){day=value;period.currentIndex=0;refresh();open()}
    function refresh(){report.text=backend.tools.report(period.currentText,day)}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            Label{text:"工作报表";font.bold:true;color:Theme.ink;font.pixelSize:18}
            GlassButton{objectName:"reportDate";text:panel.day+" ▾";onClicked:datePicker.open();Accessible.name:"选择报表日期"}
            Item{Layout.fillWidth:true}
            GlassButton{text:"关闭";Accessible.name:"关闭工作报表";objectName:"reportClose";onClicked:panel.close()}
        }
        RowLayout{
            GlassChoice{id:period;objectName:"reportPeriod";model:["日报","周报","月报"];onActivated:panel.refresh()}
            Item{Layout.fillWidth:true}
            GlassButton{text:"复制";objectName:"reportCopy";onClicked:backend.copyClip(report.text)}
            GlassButton{text:"导出";objectName:"reportExport";accent:true;onClicked:save.open()}
        }
        ScrollView{
            id:entryScroll;Layout.fillWidth:true;Layout.fillHeight:true
            RecordArea{viewport:entryScroll.contentItem;id:report;objectName:"reportText";wrapMode:TextEdit.Wrap;selectByMouse:true;textFormat:TextEdit.PlainText;padding:16;font.pixelSize:16;background:Rectangle{radius:18;color:Theme.card}}
        }
    }
    CalendarPanel{id:datePicker;objectName:"reportDatePicker";initial:panel.day;onSelected:value=>{panel.day=value;panel.refresh()}}
    FileDialog{id:save;fileMode:FileDialog.SaveFile;defaultSuffix:"txt";onAccepted:backend.tools.exportReport(selectedFile,report.text)}
}
