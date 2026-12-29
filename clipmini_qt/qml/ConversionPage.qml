import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ScrollView{
    id:root;clip:true;contentWidth:availableWidth
    objectName:"conversionPage"
    property var converter:backend.conversion
    FileDialog{id:chooser;title:"选择要在本机转换的文件";fileMode:FileDialog.OpenFiles;onAccepted:converter.addUrls(Array.from(selectedFiles).map(x=>String(x)))}
    ColumnLayout{
        width:root.availableWidth-12;spacing:10
        Rectangle{
            Layout.fillWidth:true;Layout.preferredHeight:134;radius:20;color:drop.containsDrag?Theme.highlight:Theme.card;border.color:Theme.ring
            Column{
                anchors.centerIn:parent;spacing:8
                Label{anchors.horizontalCenter:parent.horizontalCenter;text:"拖入文件，格式轻松切换";font.pixelSize:19;font.bold:true;color:Theme.ink}
                Label{anchors.horizontalCenter:parent.horizontalCenter;text:"本地离线 · 保留源文件 · 不覆盖";font.pixelSize:12;color:Theme.secondary}
                Row{anchors.horizontalCenter:parent.horizontalCenter;spacing:8
                    GlassButton{text:"选择文件";accent:true;onClicked:chooser.open()}
                    GlassButton{text:"使用剪贴板";quiet:true;onClicked:converter.fromClipboard()}
                }
            }
            DropArea{id:drop;anchors.fill:parent;onEntered:e=>{if(e.hasUrls)e.accept(Qt.CopyAction);else e.accepted=false}
                onDropped:e=>{if(e.hasUrls){converter.addUrls(Array.from(e.urls).map(x=>String(x)));e.accept(Qt.CopyAction)}}}
        }
        RowLayout{Layout.fillWidth:true;Label{text:"已选择 "+converter.files.length+" 个文件";font.bold:true;color:Theme.ink;Layout.fillWidth:true}
            GlassButton{text:"清空";quiet:true;enabled:converter.files.length>0;onClicked:converter.clear()}}
        Repeater{
            model:converter.files
            delegate:RowLayout{
                required property int index;required property var modelData
                Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideMiddle;color:Theme.ink}
                GlassButton{text:"移除";quiet:true;onClicked:converter.remove(index)}
            }
        }
        Flow{
            Layout.fillWidth:true;spacing:7
            Repeater{
                model:converter.choices
                delegate:GlassButton{
                    required property var modelData
                    text:modelData.label+" · "+modelData.hint;onClicked:converter.convert(modelData.action,"默认")
                }
            }
        }
        Label{Layout.fillWidth:true;visible:converter.files.length>0&&!converter.choices.length;text:"没有共同支持的目标格式，请分批转换。";color:Theme.warning}
        Label{visible:converter.active.length>0;text:"正在本机处理";font.bold:true;color:Theme.ink}
        Repeater{
            model:converter.active
            delegate:RowLayout{
                required property var modelData;Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideRight;color:Theme.ink}
                ProgressBar{Layout.preferredWidth:92;from:0;to:100;value:modelData.percent}
                GlassButton{text:"取消";quiet:true;onClicked:converter.cancel(modelData.id)}
            }
        }
        Label{text:"转换记录";font.bold:true;color:Theme.ink}
        Repeater{
            model:converter.results
            delegate:ColumnLayout{
                required property var modelData;Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:modelData.name+" · "+modelData.message;elide:Text.ElideRight;color:modelData.ok?Theme.ink:Theme.warning}
                RowLayout{
                    Layout.fillWidth:true;visible:modelData.ok
                    GlassButton{text:"打开文件";quiet:true;onClicked:converter.openFile(modelData.path)}
                    GlassButton{text:"打开目录";quiet:true;onClicked:converter.openFolder(modelData.path)}
                    GlassButton{text:"复制路径";quiet:true;onClicked:converter.copyPath(modelData.path)}
                }
            }
        }
        Label{Layout.fillWidth:true;text:converter.status;wrapMode:Text.Wrap;color:Theme.secondary}
    }
}
