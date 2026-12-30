import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window{
    id:panel;objectName:"conversionProgress";title:"轻延 · 转换进度";transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus
    color:"transparent";width:340;height:190
    property var c:backend.conversion
    property string latest:""
    property bool dismissed:false
    property bool suppressIdle:false
    readonly property var result:c.results.length?c.results[0]:null
    // A lingering result is not an OLE drop target; it must never obscure a new drag.
    visible:!c.dragActive&&!c.progressGuard&&c.ringStage===0&&!dismissed&&(c.active.length>0||c.conflicts.length>0||linger.running&&!suppressIdle)
    onVisibleChanged:if(visible){let p=c.progressPlacement();x=p.x;y=p.y}
    Timer{id:linger;interval:6500;onTriggered:panel.dismissed=false}
    Connections{target:c;function onChanged(){
        if(c.active.length||c.conflicts.length)panel.dismissed=false
        if(panel.result){
            let key=panel.result.name+"|"+panel.result.path+"|"+panel.result.message
            if(key!==panel.latest){panel.latest=key;panel.dismissed=false;linger.restart()}
        }}}
    FrostPane{anchors.fill:parent;radius:22;border.color:Theme.ring}
    ColumnLayout{anchors.fill:parent;anchors.margins:13;spacing:7
        RowLayout{Layout.fillWidth:true
            Label{Layout.fillWidth:true;text:c.conflicts.length?"同名文件处理":c.active.length?"本机转换中":"转换结果";font.pixelSize:16;font.bold:true;color:Theme.ink}
            GlassButton{text:"×";quiet:true;onClicked:{panel.dismissed=true;linger.stop()}}
        }
        Repeater{
            model:c.conflicts.slice(0,1)
            delegate:ColumnLayout{
                required property var modelData;Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:modelData.name+" 已存在，不会覆盖";wrapMode:Text.Wrap;color:Theme.warning}
                RowLayout{GlassButton{text:"编号另存";accent:true;onClicked:c.resolveConflict(modelData.id,true)}
                    GlassButton{text:"跳过";quiet:true;onClicked:c.resolveConflict(modelData.id,false)}}
            }
        }
        Repeater{
            model:c.active.slice(0,2)
            delegate:RowLayout{
                required property var modelData;Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideRight;color:Theme.ink}
                Rectangle{Layout.preferredWidth:70;implicitHeight:6;radius:3;color:Theme.button;Rectangle{width:parent.width*Math.max(0,Math.min(1,modelData.percent/100));height:parent.height;radius:3;color:Theme.accent;Behavior on width{enabled:Theme.motion;NumberAnimation{duration:Theme.numberTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}}}
                RollingNumber{value:modelData.percent;pixelSize:11;ink:Theme.secondary}
                GlassButton{text:"取消";quiet:true;onClicked:c.cancel(modelData.id)}
            }
        }
        Item{Layout.fillHeight:true}
        ColumnLayout{
            Layout.fillWidth:true;visible:!!panel.result
            Label{Layout.fillWidth:true;text:panel.result?panel.result.name+" · "+panel.result.message:"";color:panel.result&&panel.result.ok?Theme.accent:Theme.warning;elide:Text.ElideRight}
            Label{visible:!!panel.result&&panel.result.ok;Layout.fillWidth:true;text:panel.result?panel.result.path:"";font.pixelSize:10;color:Theme.secondary;elide:Text.ElideMiddle}
            RowLayout{visible:!!panel.result&&panel.result.ok
                GlassButton{text:"打开文件";quiet:true;onClicked:c.openFile(panel.result.path)}
                GlassButton{text:"打开目录";quiet:true;onClicked:c.openFolder(panel.result.path)}
                GlassButton{text:"复制路径";quiet:true;onClicked:if(c.copyPath(panel.result.path))confirm()}
            }
        }
    }
}
