import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtQuick.Dialogs

ColumnLayout {
    id:root
    property string section
    signal navigate()
    property var tools:backend.tools
    property string snippetId:""
    property bool library:section==="常用语"
    property bool reporting:section==="工作报表"
    property var results:[]
    function refresh(){
        if(section==="全局搜索") results=tools.search(query.text)
        if(reporting) report.text=tools.report(period.currentText)
    }
    onSectionChanged:{
        if(section!=="全局搜索")results=[]
        Qt.callLater(refresh)
    }
    Connections {target:backend;function onChanged(){if(root.visible)root.refresh()}}
    RowLayout {
        visible: !root.reporting
        GlassField { id:query;Layout.fillWidth:true;placeholderText:root.library?"搜索标题、分类和正文":"搜索记录、待办、标签、常用语和剪贴板";onTextChanged:delay.restart()
            Timer{id:delay;interval:160;onTriggered:root.refresh()}
        }
        GlassButton {visible:root.library;text:"新建";accent:true;onClicked:{root.snippetId="";name.clear();alias.clear();aliasError.text="";group.clear();body.clear();edit.open()}}
    }
    ListView {
        visible:!root.reporting; Layout.fillWidth:true; Layout.fillHeight:true;spacing:7;clip:true
        model:root.library?root.tools.snippets.filter(r=>(r.title+r.group+r.text).toLowerCase().includes(query.text.toLowerCase())):root.results
        delegate:Rectangle {
            required property var modelData
            width:ListView.view.width;height:76;radius:17;color:"transparent"
            EntryRule{}
            RowLayout {
                anchors.fill:parent;anchors.margins:10
                ColumnLayout {
                    Layout.fillWidth:true
                    Label {Layout.fillWidth:true;text:modelData.title;textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:15;color:Theme.ink}
                    Label {Layout.fillWidth:true;text:root.library?((root.tools.aliases[modelData.id]?"/"+root.tools.aliases[modelData.id]+"  ":"")+modelData.group+" · "+modelData.text):(modelData.kind+" · "+modelData.detail);textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary}
                }
                GlassButton {visible:root.library;text:"编辑";onClicked:{root.snippetId=modelData.id;name.text=modelData.title;alias.text=root.tools.aliases[modelData.id]||"";aliasError.text="";group.text=modelData.group;body.text=modelData.text;edit.open()}}
                GlassButton {
                    text:root.library||["常用","剪贴板"].includes(modelData.kind)?"复制":"打开"
                    onClicked:{
                        if(root.library) backend.copyClip(modelData.text)
                        else {let openRow=text==="打开";root.tools.jump(modelData.kind,modelData.value);if(openRow)root.navigate()}
                    }
                }
            }
        }
    }
    RowLayout {
        visible:root.reporting
        GlassChoice {id:period;model:["日报","周报","月报"];onActivated:root.refresh()}
        Item {Layout.fillWidth:true}
        GlassButton {text:"复制";onClicked:backend.copyClip(report.text)}
        GlassButton {text:"导出";accent:true;onClicked:save.open()}
    }
    ScrollView {id:entryScroll;visible:root.reporting;Layout.fillWidth:true;Layout.fillHeight:true
        RecordArea{viewport:entryScroll.contentItem;id:report;wrapMode:TextEdit.Wrap;selectByMouse:true;textFormat:TextEdit.PlainText;padding:16;font.pixelSize:16;background:Rectangle{radius:18;color:Theme.card}}
    }
    FileDialog {id:save;fileMode:FileDialog.SaveFile;defaultSuffix:"txt";onAccepted:root.tools.exportReport(selectedFile,report.text)}
    GlassDialog {
        id:edit;parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(440,parent.width-36);title:"常用语";modal:true
        ColumnLayout {
            anchors.fill:parent
            GlassField{id:name;placeholderText:"标题";Layout.fillWidth:true}
            GlassField{id:alias;Layout.fillWidth:true;placeholderText:"缩写如 bj，在记录或待办输入 /bj 后按空格";maximumLength:24}
            Label{id:aliasError;visible:!!text;color:Theme.warning}
            GlassField{id:group;placeholderText:"分类";Layout.fillWidth:true}
            ScrollView {Layout.fillWidth:true;Layout.preferredHeight:155;TextArea{id:body;placeholderText:"正文";wrapMode:TextEdit.Wrap}}
            RowLayout {
                GlassButton {visible:!!root.snippetId;text:"删除";onClicked:if(root.tools.snippet(root.snippetId,"","",""))edit.close()}
                Item{Layout.fillWidth:true}
                GlassButton{text:"取消";onClicked:edit.close()}
                GlassButton{text:"保存";enabled:!!body.text.trim();accent:true;onClicked:if(root.tools.snippet(root.snippetId,name.text,group.text,body.text,alias.text))edit.close();else aliasError.text="缩写须以字母开头，且不能重复"}
            }
        }
    }
}
