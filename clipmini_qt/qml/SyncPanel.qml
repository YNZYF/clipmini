import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id:panel;objectName:"syncPanel"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(540,parent.width-24);height:Math.min(pair?525:235,parent.height-24);padding:18
    background:Rectangle{color:Theme.sheet;radius:22;border.color:Theme.stroke}
    property var info:({})
    property int number:0
    property var pair:(info.pairs||[])[number]
    property string choice:""
    property string error:""
    function refresh(){
        info=backend.tools.diagnostics()
        number=Math.max(0,Math.min(number,info.pairs.length-1))
    }
    function resolve(key,mode){
        error=backend.tools.resolveConflict(key,mode)?"":"内容已变更或备份失败，未移除任何版本"
        refresh()
    }
    onAboutToShow:{error="";refresh()}
    Timer{interval:1000;repeat:true;running:panel.visible && !confirm.visible;onTriggered:panel.refresh()}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            Label{text:"同步诊断";color:Theme.ink;font.bold:true;font.pixelSize:19;Layout.fillWidth:true}
            GlassButton{text:"立即同步";enabled:!!panel.info.paired && !panel.info.busy;onClicked:{backend.syncNow();panel.refresh()}}
            GlassButton{text:"关闭";onClicked:panel.close()}
        }
        Label{text:panel.info.paired?panel.info.status+(panel.info.busy?"":" · "+panel.info.wait+" 秒后检查"):"未启用同步，请导入配对文件";color:Theme.accent;Layout.fillWidth:true;wrapMode:Text.Wrap}
        Label{text:"上次成功  "+(panel.info.success||"暂无")+"   ·   版本 "+(panel.info.revision||0);color:Theme.secondary}
        Label{visible:!!panel.info.conflicts;text:"最近冲突  "+panel.info.stamp+"  ·  "+panel.info.conflicts+" 处，合并前已备份";color:Theme.secondary}
        RowLayout{
            Label{Layout.fillWidth:true;text:panel.pair?"版本对照   "+(panel.number+1)+" / "+panel.info.pairs.length:"没有待对照的双版本记录或待办";color:Theme.ink;font.bold:true}
            GlassButton{text:"‹";visible:!!panel.pair;enabled:panel.number>0;onClicked:panel.number--}
            GlassButton{text:"›";visible:!!panel.pair;enabled:panel.number+1<(panel.info.pairs||[]).length;onClicked:panel.number++}
        }
        RowLayout{
            Layout.fillHeight:true;Layout.fillWidth:true
            Repeater{
                model:["本机","云端"]
                ColumnLayout{
                    required property string modelData
                    required property int index
                    Layout.fillWidth:true;Layout.preferredWidth:1;visible:!!panel.pair
                    Label{text:modelData;color:Theme.secondary}
                    ScrollView{
                        Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                        TextArea{readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;color:Theme.ink
                            background:Rectangle{radius:12;color:Theme.paper}
                            text:panel.pair?(index?panel.pair.remote:panel.pair.local):""}
                    }
                    GlassButton{text:"只保留"+modelData;enabled:!!panel.pair && panel.pair.safe;onClicked:{panel.choice=index?"remote":"local";confirm.open()}}
                }
            }
        }
        Label{visible:!!text;text:panel.error||(panel.pair && !panel.pair.safe?"合并后有新编辑，仅允许保留两份。":"");color:Theme.warning;wrapMode:Text.Wrap;Layout.fillWidth:true}
        GlassButton{visible:!!panel.pair;text:"保留两份";Layout.alignment:Qt.AlignHCenter;onClicked:panel.resolve(panel.pair.key,"both")}
    }
    Dialog{
        id:confirm;parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        title:panel.choice==="local"?"只保留本机版本？":"只保留云端版本？"
        Label{text:"将先备份，再移除另一份并同步。"}
        standardButtons:Dialog.Cancel|Dialog.Ok
        onAccepted:panel.resolve(panel.pair.key,panel.choice)
    }
}
