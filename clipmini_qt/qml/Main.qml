import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Window

ApplicationWindow {
    id: main
    visible: true
    width: 960; height: 660
    minimumWidth: 650; minimumHeight: 500
    title: "Lenny 轻记 · 3.0 Preview"
    color: "#e1ebf4"
    function restoreMain() {
        floating.hide()
        main.showNormal()
        main.raise()
        main.requestActivate()
    }
    property string section: "workspace"
    onClosing: function(close) {
        close.accepted=false
        editor.resetForm()
        if (backend.flush()) { main.hide(); floating.showPanel() }
    }
    background: Rectangle {
        Rectangle { width:parent.width*0.55; height:width; x:parent.width*0.6; y:-height*0.45; radius:width/2; color:"#33ffffff" }
        Rectangle { width:parent.width*0.55; height:width; x:-width*0.2; y:parent.height*0.65; radius:width/2; color:"#35a2cfef" }
        gradient: Gradient {
            GradientStop { position: 0; color: "#d5e7fa" }
            GradientStop { position: 0.5; color: "#edf3fa" }
            GradientStop { position: 1; color: "#e5dff2" }
        }
    }
    RowLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 16
        Rectangle {
            Layout.preferredWidth: 200
            Layout.fillHeight: true
            radius: 24
            color: "#aaffffff"
            border.color: "#f0ffffff"
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 14; spacing: 8
                Label { text: "Lenny 轻记"; color: "#20364d"; font.pixelSize: 25; font.bold:true }

                Item { height: 12 }
                GlassButton { Layout.fillWidth:true; text:"今日记录"; accent: main.section==="workspace" && backend.kind==="notes"; onClicked: { if (backend.selectPage("")) main.section="workspace" } }
                GlassButton { Layout.fillWidth:true; text:"待办事项"; accent: main.section==="workspace" && backend.kind==="tasks"; onClicked: { if (backend.selectPage("@tasks")) main.section="workspace" } }
                GlassButton { Layout.fillWidth:true; text:"剪贴板"; accent:main.section==="clips"; onClicked:main.section="clips" }
                Item { Layout.fillHeight: true }
                GlassButton { Layout.fillWidth:true; text:"设置"; accent:main.section==="settings"; onClicked:main.section="settings" }
                GlassButton { Layout.fillWidth:true; text:"退出轻记"; onClicked: if(backend.flush()) Qt.quit() }
                GlassButton { Layout.fillWidth:true; text:"收起到悬浮窗"; onClicked: if(backend.flush()) { editor.resetForm(); main.hide(); floating.showPanel() } }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
            RowLayout {
                Layout.fillWidth: true
                Label { text: main.section==="workspace" ? (backend.kind==="notes" ? "记录" : "待办") : main.section==="clips" ? "剪贴板" : "设置"; font.pixelSize: 25; font.bold:true; color:"#20364d" }
                Item { Layout.fillWidth: true }
                Label { text: backend.syncStatus; font.pixelSize: 11; color:"#56718e" }
            }
            PageBar { visible:main.section==="workspace"; Layout.fillWidth:true; onChangedPage: editor.resetForm() }
            Editor { id:editor; visible:main.section==="workspace"; Layout.fillWidth:true; Layout.fillHeight:true }
            ColumnLayout {
                visible:main.section==="clips"; Layout.fillWidth:true; Layout.fillHeight:true
                TextField { id:search; Layout.fillWidth:true; placeholderText:"搜索剪贴板" }
                ListView {
                    Layout.fillWidth:true; Layout.fillHeight:true; clip:true; spacing:7
                    model:backend.clips.filter(function(c){return c.text.toLowerCase().indexOf(search.text.toLowerCase())>=0})
                    delegate: Rectangle {
                        required property var modelData
                        width:ListView.view.width; height:modelData.image?94:68
                        radius:16; color:"#baffffff"
                        RowLayout {
                            anchors.fill:parent; anchors.margins:8
                            Image { visible:!!modelData.image; source:modelData.image; Layout.preferredWidth:75; Layout.fillHeight:true; fillMode:Image.PreserveAspectFit }
                            Label { Layout.fillWidth:true; text:modelData.text; textFormat:Text.PlainText; color:"#25405a"; wrapMode:Text.Wrap; maximumLineCount:2; elide:Text.ElideRight }
                            GlassButton { text:"复制"; onClicked:backend.copyClip(modelData.text) }
                            GlassButton { text:modelData.pinned?"取消置顶":"置顶"; onClicked:backend.pinClip(modelData.text) }
                            GlassButton { text:"删除"; onClicked:backend.deleteClip(modelData.text) }
                        }
                    }
                }
            }
            ColumnLayout {
                visible:main.section==="settings"; Layout.fillWidth:true; Layout.fillHeight:true; spacing:12
                Label { text:"数据与隐私"; font.pixelSize:19; font.bold:true; color:"#20364d" }
                RowLayout { Label { text:"云端同步"; Layout.fillWidth:true } GlassButton { text:"导入配对文件"; onClicked:pairDialog.open() } GlassButton { text:"立即同步"; onClicked:backend.syncNow() } }
                RowLayout { Label { text:"自动记录剪贴板"; Layout.fillWidth:true } Switch { checked:!backend.paused; onClicked: backend.pauseCapture() } }
                RowLayout {
                    Label { text:"未置顶图片保留"; Layout.fillWidth:true }
                    ComboBox {
                        model:[1,3,7,15,30,60,90,0]; currentIndex:model.indexOf(backend.retention)
                        delegate:ItemDelegate { required property int modelData; text:modelData?modelData+" 天":"不清理"; width:parent.width }
                        displayText:currentValue?currentValue+" 天":"不清理"
                        onActivated:backend.setRetention(currentValue)
                    }
                }
                RowLayout { Label { text:"运行日志（不含记录内容）"; Layout.fillWidth:true } GlassButton { text:"打开日志"; onClicked:backend.openLogs() } }
                Label { text:backend.errorText; visible:!!backend.errorText; color:"#ac4248" }
                Label { text:"3.0 开发预览 · 旧版文件保留"; color:"#688099" }
                Item { Layout.fillHeight:true }
            }
            RowLayout {
                Layout.fillWidth:true
                Label { text:backend.status; color:"#647d95"; font.pixelSize:12 }
                Item { Layout.fillWidth:true }
                Label { visible:main.section==="workspace" && backend.kind==="notes"; text:backend.noteText.length+" 字"; color:"#647d95"; font.pixelSize:12 }
            }
        }
    }
    FileDialog { id:pairDialog; title:"选择配对文件"; nameFilters:["JSON (*.json)"]; onAccepted: backend.pairFile(selectedFile) }
    FloatingWindow { id:floating; mainWindow:main }
}
