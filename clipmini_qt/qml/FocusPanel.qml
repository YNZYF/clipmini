import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Popup{
    id:panel
    objectName:"focusPanel"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(426,parent.width-20);height:Math.min((data.rows||[]).length?476:365,parent.height-24);padding:15
    background:Rectangle{color:Theme.sheet;radius:22;border.color:Theme.stroke}
    property var clock:backend.focusClock
    property var state:clock.state
    property var data:({})
    property int days:1
    property string error:""
    function refresh(){if(visible)data=clock.stats(days)}
    function begin(key){
        picker.currentIndex=Math.max(0,picker.model.findIndex(t=>t.id===key))
        error="";open()
    }
    function result(ok){error=ok?"":"操作未保存，请检查待办状态与磁盘权限";refresh()}
    onOpened:refresh()
    onDaysChanged:refresh()
    Connections{target:panel.clock;function onChanged(){if(!panel.clock.state.active)panel.refresh()}}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            Label{text:"专注计时";font.bold:true;font.pixelSize:18;color:Theme.ink;Layout.fillWidth:true}
            GlassButton{text:"关闭";onClicked:panel.close()}
        }
        GlassChoice{
            id:picker;Layout.fillWidth:true;visible:!panel.state.active
            model:[{text:"自由专注",id:""}].concat(panel.clock.choices);textRole:"text";valueRole:"id"
        }
        Label{visible:!!panel.state.active;Layout.fillWidth:true;text:panel.state.title||"";color:Theme.secondary;textFormat:Text.PlainText;elide:Text.ElideRight}
        Label{Layout.alignment:Qt.AlignHCenter;text:panel.state.active?panel.state.display:duration.value+":00";font.pixelSize:40;font.bold:true;color:Theme.accent}
        ProgressBar{visible:!!panel.state.active;Layout.fillWidth:true;value:panel.state.fraction||0}
        RowLayout{
            visible:!panel.state.active
            SpinBox{id:duration;from:1;to:120;value:25;editable:true;Layout.fillWidth:true}
            GlassButton{text:"开始专注";accent:true;onClicked:panel.result(panel.clock.start(picker.currentValue||"",duration.value,false))}
            GlassButton{text:"休息 5 分";onClicked:panel.result(panel.clock.start("",5,true))}
        }
        RowLayout{
            visible:!!panel.state.active
            GlassButton{text:panel.state.paused?"继续":"暂停";Layout.fillWidth:true;onClicked:panel.result(panel.clock.toggle())}
            GlassButton{text:"结束并记录";Layout.fillWidth:true;onClicked:panel.result(panel.clock.stop())}
        }
        Label{visible:!!text;text:panel.error;color:Theme.warning}
        RowLayout{
            GlassButton{text:"今天";accent:panel.days===1;onClicked:panel.days=1}
            GlassButton{text:"近七天";accent:panel.days===7;onClicked:panel.days=7}
        }
        Label{color:Theme.ink;text:(panel.data.minutes||0)+" 分钟  ·  "+(panel.data.rounds||0)+" 轮专注  ·  完成 "+(panel.data.done||0)+" 项待办"}
        Label{visible:!(panel.data.rows||[]).length;text:"结束专注后，这里会按待办统计用时。";color:Theme.secondary}
        ListView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true;model:panel.data.rows||[]
            delegate:Label{required property var modelData;width:ListView.view.width;height:30;elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.secondary;text:modelData.minutes+" 分钟   "+modelData.title}
        }
    }
}
