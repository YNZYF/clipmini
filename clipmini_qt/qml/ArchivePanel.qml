import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Popup {
    id:panel
    objectName:"archivePanel"
    required property var host
    readonly property var service:backend.archive
    readonly property var state:service.state
    property string action:"export"
    parent:Overlay.overlay;anchors.centerIn:parent
    width:Math.min(568,parent.width-32)
    height:Math.min(524,parent.height-32)
    padding:20;modal:true;focus:true
    background:SheetSurface{radius:22}
    FolderDialog{
        id:folder
        title:panel.action==="restore"?"选择保存位置，轻延会新建独立目录":"选择本地备份文件夹"
        onAccepted:if(panel.host.saveData())panel.service.start(panel.action,selectedFolder,clips.checked)
    }
    FileDialog{
        id:picker
        title:"选择轻延备份";nameFilters:["轻延备份 (*.qybackup)"]
        onAccepted:panel.service.start("check",selectedFile,false)
    }
    ColumnLayout{
        anchors.fill:parent;spacing:10
        RowLayout{
            Layout.fillWidth:true
            Label{text:"完整备份与恢复";font.pixelSize:20;font.bold:true;color:Theme.ink;Layout.fillWidth:true}
            GlassButton{text:"关闭";quiet:true;onClicked:panel.close()}
        }
        ScrollView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
            ColumnLayout{
                width:parent.width;spacing:12
                Label{Layout.fillWidth:true;text:"记录、待办、笔记、灵感、应用内图片、收藏、桌面贴签、布局、专注统计与本机设置。外部文件只保留原路径。";wrapMode:Text.Wrap;color:Theme.secondary;lineHeight:1.25}
                RowLayout{
                    Label{Layout.fillWidth:true;text:"本次包含剪贴板历史和截图";color:Theme.ink}
                    GlassSwitch{id:clips;checked:true;enabled:!panel.state.busy}
                }
                RowLayout{
                    enabled:!panel.state.busy
                    GlassButton{objectName:"archiveExport";text:"创建备份";accent:true;onClicked:{panel.action="export";folder.open()}}
                    GlassButton{objectName:"archiveCheck";text:"选择备份并校验";onClicked:picker.open()}
                }
                Rectangle{Layout.fillWidth:true;implicitHeight:1;color:Theme.divider}
                RowLayout{
                    Label{Layout.fillWidth:true;text:"每日完整备份";color:Theme.ink;font.bold:true}
                    GlassButton{text:"打开目录";visible:panel.service.daily;quiet:true;onClicked:panel.service.showDaily()}
                    GlassSwitch{checked:panel.service.daily;enabled:!panel.state.busy;onClicked:panel.service.schedule(checked)}
                }
                Label{Layout.fillWidth:true;text:"开启后每天运行时自动备份一次，包含剪贴板和截图，保留最近 7 份。备份未加密，请保存在私人目录。";wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12}
                Label{Layout.fillWidth:true;text:"不导出 API 密钥或配对凭据。加密的 AI 对话仅原 Windows 账户可读。恢复到独立目录，默认离线，不覆盖现有资料。";wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12}
                Label{Layout.fillWidth:true;text:panel.state.status;textFormat:Text.PlainText;visible:!!text;color:Theme.ink;wrapMode:Text.WrapAnywhere;lineHeight:1.24}
                ProgressBar{visible:panel.state.busy;indeterminate:true;Layout.fillWidth:true}
                GlassButton{visible:panel.state.ready;text:"恢复到新目录";accent:true;onClicked:{panel.action="restore";folder.open()}}
                GlassButton{visible:panel.state.output;text:"打开所在目录";onClicked:panel.service.reveal()}
            }
        }
    }
}
