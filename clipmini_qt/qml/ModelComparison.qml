import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
Popup{
    id:panel;objectName:"modelComparison"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true;padding:14
    width:Math.min(530,parent.width-14);height:Math.min(540,parent.height-14)
    background:Rectangle{color:Theme.sheet;radius:20;border.color:Theme.stroke}
    property var chosen:[]
    property var service:backend.assistant
    property string sourceText:""
    property string instruction:""
    property string action:""
    property int position:-1
    property bool running:position>=0
    function begin(value,mode,extra){
        sourceText=value;action=mode;instruction=extra;chosen=[];output.clear();open()
    }
    function send(){
        if(!visible || !running)return
        service.compareText(chosen[position],sourceText,action,instruction)
    }
    function stop(){
        next.stop()
        if(running){position=-1;service.cancel()}
    }
    onClosed:{stop();sourceText="";instruction="";output.clear();chosen=[]}
    Timer{id:next;interval:20;onTriggered:panel.send()}
    Connections{
        target:panel.service
        function onCompleted(message,rows,report){
            if(!panel.visible || !panel.running)return
            let name=panel.service.models[panel.chosen[panel.position]]
            output.append(name+"\n"+(message||report)+"\n")
            if(panel.position+1>=panel.chosen.length)panel.position=-1
            else{panel.position++;next.restart()}
        }
    }
    ColumnLayout{
        anchors.fill:parent;spacing:6
        RowLayout{
            Label{Layout.fillWidth:true;text:"多选对比 · "+panel.action;font.bold:true;color:Theme.ink}
            GlassButton{text:panel.running?"停止":"关闭";onClicked:panel.running?panel.stop():panel.close()}
        }
        Label{visible:!output.length && !panel.running;Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary
            text:"勾选 2 至 4 个模型。原文和要求将分别发送，按次计费，不附带历史对话。"}
        ListView{
            visible:!output.length && !panel.running;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            model:panel.service.models
            delegate:CheckBox{
                required property int index
                required property string modelData
                width:ListView.view.width;text:modelData
                checked:panel.chosen.includes(index);enabled:checked || panel.chosen.length<4
                onClicked:panel.chosen=checked?panel.chosen.concat(index):panel.chosen.filter(n=>n!==index)
            }
        }
        ScrollView{
            visible:output.length>0 || panel.running;clip:true;Layout.fillWidth:true;Layout.fillHeight:true
            TextArea{id:output;objectName:"comparisonOutput";readOnly:true;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;selectByMouse:true;color:Theme.ink
                background:Rectangle{color:Theme.paper;radius:12}}
        }
        GlassButton{
            Layout.fillWidth:true;accent:true;enabled:!panel.running && !panel.service.busy && panel.chosen.length>=2
            text:panel.running?"正在请求 "+(panel.position+1)+" / "+panel.chosen.length:output.length?"重新选择":"发送给选中的 "+panel.chosen.length+" 个模型"
            onClicked:if(output.length){output.clear();panel.chosen=[]}else{panel.position=0;panel.send()}
        }
    }
}
