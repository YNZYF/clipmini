import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Popup {
    id:details
    modal:true;padding:16
    parent:Overlay.overlay;anchors.centerIn:parent
    width:Math.min(366,parent.width-20);height:Math.min(325+Math.min(4,childrenList.length)*39+(details.task.clock?43:0),parent.height-30)
    signal startFocus(string key)
    property var task:({})
    property var childrenList:[]
    function load(t){
        task=t
        childrenList=t.options.checklist||[]
        priority.currentIndex=priority.model.indexOf(t.options.priority||"普通")
        repeatBox.currentIndex=repeatBox.model.indexOf(t.options.repeat||"不重复")
        open()
    }
    background:SheetSurface{}
    ColumnLayout {
        anchors.fill:parent
        SectionTitle{text:"待办详情"}
        Label{text:details.task.text||"";textFormat:Text.PlainText;Layout.fillWidth:true;elide:Text.ElideRight;font.bold:true;font.pixelSize:16}
        RowLayout {
            Label{text:"优先级"}
            GlassChoice{id:priority;model:["高","普通","低"];Layout.preferredWidth:86}
            GlassChoice{id:repeatBox;model:["不重复","每天","工作日","每周","每月"];Layout.fillWidth:true}
        }
        Label{visible:repeatBox.currentIndex>0&&!details.task.due;text:"请先在编辑中设置日期";color:Theme.warning}
        SectionTitle{text:"子任务"+(details.childrenList.length?"  ·  "+details.childrenList.length:"")}
        RowLayout {
            GlassField{id:child;placeholderText:"子任务";Layout.fillWidth:true;onAccepted:add.clicked()}
            GlassButton{id:add;text:"添加";enabled:!!child.text.trim();onClicked:if(child.text.trim()){details.childrenList=details.childrenList.concat([{id:Date.now().toString(),text:child.text.trim(),done:false}]);child.clear()}}
        }
        ListView {
            Layout.fillWidth:true; Layout.fillHeight:true;clip:true;model:details.childrenList
            delegate:RowLayout {
                required property int index
                required property var modelData
                width:ListView.view.width
                GlassCheck{id:subCheck;checked:modelData.done;onClicked:details.childrenList[index].done=checked}
                Label{Layout.fillWidth:true;text:modelData.text;font.strikeout:subCheck.checked;opacity:subCheck.checked?.6:1;Behavior on opacity{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}} textFormat:Text.PlainText;elide:Text.ElideRight}
                GlassButton{text:"移除";onClicked:details.childrenList=details.childrenList.filter((v,i)=>i!==index)}
            }
        }
        RowLayout {
            visible:!!details.task.clock && !details.task.completed
            Label{text:"稍后提醒"}
            Repeater{model:[5,10,30,60];GlassButton{required property int modelData;text:modelData+"分";onClicked:{backend.tools.snooze(details.task.id,modelData);details.close()}}}
        }
        RowLayout {
            GlassButton{text:"专注";visible:!details.task.completed;onClicked:{details.close();details.startFocus(details.task.id)}}
            GlassButton{text:"取消";onClicked:details.close()}
            Item{Layout.fillWidth:true}
            GlassButton{text:"保存";accent:true;enabled:repeatBox.currentIndex===0||!!details.task.due;onClicked:if(backend.tools.details(details.task.id,priority.currentText,repeatBox.currentText,details.childrenList))details.close()}
        }
    }
}
