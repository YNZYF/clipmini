import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtQuick.Dialogs

ColumnLayout {
    id:root
    function placement(){
        refresh()
        return {title:"搜索结果",scope:"search:"+query.text.trim(),rows:matches.model.map(t=>({uid:t.sortKey,title:t.title,kind:t.kind}))}
    }
    function openPlaced(uid){
        let row=results.find(t=>t.sortKey===uid)
        if(!row)return
        tools.jump(row.kind,row.value)
        if(!["常用","剪贴板"].includes(row.kind))navigate()
    }
    property string section
    signal navigate()
    property var tools:backend.tools
    property string snippetId:""
    property bool library:section==="常用语"
    property bool reporting:section==="工作报表"
    property var results:[]
    function refresh(){
        if(section==="全局搜索"){
            let rows=tools.search(query.text)
            let rank=new Map((tools.readPlacement("search-order:"+query.text.trim()).order||[]).map((k,i)=>[k,i]))
            if(rank.size)rows.sort((a,b)=>(rank.get(a.sortKey)??999999)-(rank.get(b.sortKey)??999999))
            results=rows
        }
        if(reporting) report.text=tools.report(period.currentText)
    }
    onSectionChanged:{
        if(section!=="全局搜索"){results=[];scope="全部"}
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
    RowLayout{
        visible:root.section==="全局搜索"
        spacing:6
        Repeater{
            model:["全部","记录","待办","剪贴板","常用"]
            GlassButton{
                required property string modelData
                text:modelData;quiet:true;accent:root.scope===modelData
                leftPadding:9;rightPadding:9
                onClicked:root.scope=modelData
            }
        }
        Item{Layout.fillWidth:true}
        Label{text:matches.count+" 条结果";color:Theme.secondary;font.pixelSize:12}
    }
    property string scope:"全部"
    ListView {
        id:matches
        property var orderBoard:HoldOrder{host:matches}
        ScrollBar.vertical:ScrollBar{}
        Label{visible:root.section==="全局搜索" && !matches.count;anchors.centerIn:parent;color:Theme.secondary;text:query.text.trim()?"没有匹配结果，试试其他关键词或分类":"输入关键词查找内容"}
        onModelChanged:positionViewAtBeginning()
        visible:!root.reporting; Layout.fillWidth:true; Layout.fillHeight:true;spacing:7;clip:true
        model:root.library?root.tools.snippets.filter(r=>(r.title+r.group+r.text).toLowerCase().includes(query.text.toLowerCase())):(root.scope==="全部"?root.results:root.results.filter(r=>r.kind===root.scope))
        delegate:Rectangle {
            required property var modelData
            id:resultRow
            required property int index
            z:searchActions.moving?10:1
            transform:OrderShift{rail:searchActions}
            width:ListView.view.width-8;height:root.library?76:Math.max(76,summary.implicitHeight+26);radius:14
            color:root.library?"transparent":hit.hovered?Theme.hover:Theme.card
            HoverHandler{id:hit}
            SwipeRail{
                id:searchActions;anchors.fill:parent;orderBoard:matches.orderBoard;rowIndex:resultRow.index
                onDropped:i=>{
                    let a=root.results.slice(),pos=r=>a.findIndex(t=>t.kind===r.kind&&t.value===r.value),target=pos(matches.model[i]),src=pos(resultRow.modelData)
                    if(src<0||target<0)return
                    a.splice(target,0,a.splice(src,1)[0]);if(root.tools.storePlacement("search-order:"+query.text.trim(),{order:a.map(row=>row.sortKey)}))root.results=a
                }
                tag:"search";canPin:false;canDelete:false;visible:!root.library
                caption:resultRow.modelData.title
                tools:resultRow.modelData.kind==="剪贴板"?["复制","收藏","贴桌面"]:["打开","复制","转记录","转待办","贴桌面"].filter(t=>!(resultRow.modelData.kind==="待办"&&t==="转待办")&&!(resultRow.modelData.kind==="记录"&&t==="转记录")&&!(resultRow.modelData.kind==="常用"&&t==="打开"))
                onAction:label=>{
                    let r=resultRow.modelData,v=root.tools.resultText(r.kind,r.value)
                    if(label==="打开"){root.tools.jump(r.kind,r.value);root.navigate()}
                    else if(label==="复制")backend.copyClip(v)
                    else if(label==="收藏")backend.memory.collect(v)
                    else if(label==="贴桌面"){let a=root.tools.clipArea();backend.desktopPins.pinClip(v,"",a.cx,a.cy)}
                    else root.tools.transfer(label==="转待办"?"tasks":"notes",v)
                }
            }
            EntryRule{visible:root.library}
            RowLayout {
                anchors.fill:parent;anchors.margins:12;spacing:12;opacity:searchActions.reveal?0:1
                Rectangle{visible:!root.library;implicitWidth:56;implicitHeight:26;radius:8;color:modelData.kind==="待办"?Theme.pinButton:Theme.field
                    Label{anchors.centerIn:parent;text:resultRow.modelData.kind||"";font.pixelSize:12;color:resultRow.modelData.kind==="待办"?Theme.success:Theme.accent}}
                ColumnLayout {
                    id:summary;spacing:5;Layout.fillWidth:true
                    Label {Layout.fillWidth:true;text:modelData.title;wrapMode:Text.Wrap;maximumLineCount:root.library?1:3;lineHeight:1.16;textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:15;color:Theme.ink}
                    Label {Layout.fillWidth:true;text:root.library?((root.tools.aliases[modelData.id]?"/"+root.tools.aliases[modelData.id]+"  ":"")+modelData.group+" · "+modelData.text):(modelData.detail||"");textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:13;visible:!!text}
                }
                ActionGrip{rail:searchActions;objectName:"searchActionGrip"+resultRow.index}
                MoveGrip{rail:searchActions;objectName:"searchMove"+resultRow.index}
                GlassButton {visible:root.library;text:"编辑";onClicked:{root.snippetId=modelData.id;name.text=modelData.title;alias.text=root.tools.aliases[modelData.id]||"";aliasError.text="";group.text=modelData.group;body.text=modelData.text;edit.open()}}
                GlassButton {
                    quiet:!root.library;accent:!root.library;text:root.library||["常用","剪贴板"].includes(modelData.kind)?"复制":"打开"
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
ActionShelf{label:"报表操作"
        GlassButton {text:"复制";onClicked:backend.copyClip(report.text)}
        GlassButton {text:"导出";accent:true;onClicked:save.open()}
}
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
