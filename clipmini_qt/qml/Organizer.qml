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
        navigate(row.kind,row.value)
    }
    property string section
    signal navigate(string kind,string key)
    property string relatedKind:""
    property string relatedKey:""
    property bool connecting:false
    readonly property bool related:!!relatedKind
    function togglePicker(){
        connecting=!connecting;query.clear();scope="全部";refresh()
        if(connecting)query.forceActiveFocus()
    }
    function openOrLink(row){
        if(connecting){
            if(tools.associate(relatedKind,relatedKey,row.kind,row.value,true))togglePicker()
        }else navigate(row.kind,row.value)
    }
    function resetSearch(){
        connecting=false;relatedKind="";relatedKey="";query.clear();scope="全部";delay.stop();results=[]
    }
    function start(kind,key){
        connecting=false;relatedKind=kind||"";relatedKey=key||""
        query.clear();scope="全部";refresh()
        if(!related)query.forceActiveFocus()
    }
    function marked(value){
        let raw=(value||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
        let term=query.text.trim().split(/\s+/)[0]
        if(!term || term.length>64 || /[<>&]/.test(term))return raw
        let at=raw.toLowerCase().indexOf(term.toLowerCase())
        if(at<0)return raw
        return raw.substring(0,at)+"<b><font color='"+Theme.accent+"'>"+raw.substring(at,at+term.length)+"</font></b>"+raw.substring(at+term.length)
    }
    function activate(){
        if(delay.running){delay.stop();refresh()}
        let r=matches.model[Math.max(matches.currentIndex,0)]
        if(r)openOrLink(r)
    }
    property var tools:backend.tools
    property string snippetId:""
    property bool library:section==="常用语"
    property bool reporting:section==="工作报表"
    property var results:[]
    function refresh(){
        if(section==="全局搜索"){
            let rows=related&&!connecting?tools.linked(relatedKind,relatedKey):tools.findAll(query.text,scope)
            if(connecting)rows=rows.filter(t=>t.kind!==relatedKind||t.value!==relatedKey)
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
    Connections {target:backend;function onChanged(){if(root.visible)delay.restart()}}
    Connections {target:backend.notebook;function onChanged(){if(root.visible)delay.restart()}}
    Connections {target:backend.memory;function onChanged(){if(root.visible)delay.restart()}}
    Connections {target:backend.desktopPins;function onChanged(){if(root.visible)delay.restart()}}
    RowLayout {
        visible: !root.reporting&&(!root.related||root.connecting)
        GlassField { id:query;objectName:"globalQuery";Layout.fillWidth:true;Layout.minimumWidth:0;placeholderText:root.library?"搜索标题、分类和正文":root.width<460?"标题、正文、标签或附件":"搜索全部空间的记录、待办、笔记、图片和附件名"
            onTextChanged:delay.restart()
            onAccepted:if(!root.library)root.activate()
            Keys.onDownPressed:if(matches.count)matches.currentIndex=(matches.currentIndex+1)%matches.count
            Keys.onUpPressed:if(matches.count)matches.currentIndex=(matches.currentIndex+matches.count-1)%matches.count
            Timer{id:delay;interval:155;onTriggered:root.refresh()}
        }
        GlassButton{
            visible:!root.library;text:root.scope+"  ﹀";implicitHeight:32
            onClicked:categories.open()
            GlassMenu{id:categories;x:parent.width-width;implicitWidth:130
                Repeater{
                    model:["全部","记录","待办","灵机一动","备忘录","剪贴板","记忆窗格","桌面贴签","常用"]
                    GlassMenuItem{required property string modelData
                        text:modelData==="常用"?"常用语":modelData
                        implicitHeight:Math.min(34,Math.max(23,Math.floor((root.height-30)/9)))
                        onTriggered:{root.scope=modelData;root.refresh();query.forceActiveFocus()}
                    }
                }
            }
        }
        GlassButton {visible:root.library;text:"新建";accent:true;onClicked:{root.snippetId="";name.clear();alias.clear();aliasError.text="";group.clear();body.clear();edit.open()}}
    }
    Label{
        visible:root.section==="全局搜索"&&matches.count>0
        color:Theme.secondary;font.pixelSize:12;leftPadding:5
        text:matches.count+(root.related&&!root.connecting?" 条关联内容":" 条结果   ·   ↑ ↓ 选择   Enter 打开或复制")
    }
    property string scope:"全部"
    ListView {
        id:matches;objectName:"globalResults"
        property var orderBoard:HoldOrder{host:matches}
        ScrollBar.vertical:ScrollBar{}
        Label{visible:root.section==="全局搜索" && !matches.count;anchors.centerIn:parent;color:Theme.secondary;text:root.connecting&&!query.text.trim()?"搜索要关联的内容":root.related&&!root.connecting?"还没有关联内容":query.text.trim()?"没有匹配结果，试试其他关键词或分类":"试试「今天」「本周」或标签名"}
        onModelChanged:{currentIndex=count?0:-1;positionViewAtBeginning()}
        visible:!root.reporting; Layout.fillWidth:true; Layout.fillHeight:true;spacing:7;clip:true
        model:root.library?root.tools.snippets.filter(r=>(r.title+r.group+r.text).toLowerCase().includes(query.text.toLowerCase())):(root.scope==="全部"?root.results:root.results.filter(r=>r.kind===root.scope))
        delegate:Rectangle {
            required property var modelData
            id:resultRow
            required property int index
            z:searchActions.moving?10:1
            transform:OrderShift{rail:searchActions}
            width:ListView.view.width-8;height:root.library?76:Math.max(76,summary.implicitHeight+26);radius:14
            color:root.library?"transparent":ListView.isCurrentItem?Theme.highlight:hit.hovered?Theme.hover:Theme.card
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
                tools:root.connecting?["关联此项"]:root.related?["打开","解除关联"]:resultRow.modelData.image?["复制"]:["打开","复制","转记录","转待办","转备忘录","查看关联"].filter(t=>{
                    let k=resultRow.modelData.kind
                    return !(t==="打开"&&["常用","剪贴板","记忆窗格"].includes(k))&&t!=="转"+k
                }).concat(resultRow.modelData.kind==="剪贴板"?["收藏","贴桌面"]:["贴桌面"])
                onAction:label=>{
                    let r=resultRow.modelData,v=root.tools.resultText(r.kind,r.value)
                    if(label==="关联此项")root.openOrLink(r)
                    else if(label==="解除关联"){root.tools.associate(root.relatedKind,root.relatedKey,r.kind,r.value,false);root.refresh()}
                    else if(label==="打开")root.navigate(r.kind,r.value)
                    else if(label==="复制"){
                        if(["剪贴板","记忆窗格","常用"].includes(r.kind))root.tools.jump(r.kind,r.value)
                        else backend.copyPlain(v)
                    }
                    else if(label==="查看关联")root.start(r.kind,r.value)
                    else if(label==="收藏")backend.memory.collect(v)
                    else if(label==="贴桌面"){let a=root.tools.clipArea();backend.desktopPins.pinClip(v,"",a.cx,a.cy)}
                    else root.tools.sendTo(r.kind,r.value,label.slice(1))
                }
            }
            EntryRule{visible:root.library}
            RowLayout {
                anchors.fill:parent;anchors.margins:root.width<420?6:12;spacing:root.width<420?4:10;opacity:searchActions.reveal?0:1
                Rectangle{visible:!root.library;implicitWidth:60;implicitHeight:26;radius:8;color:modelData.kind==="待办"?Theme.pinButton:Theme.field
                    Label{anchors.centerIn:parent;text:resultRow.modelData.kind||"";font.pixelSize:12;color:resultRow.modelData.kind==="待办"?Theme.success:Theme.accent}}
                ColumnLayout {
                    id:summary;spacing:5;Layout.fillWidth:true
                    Label {Layout.fillWidth:true;text:root.marked(modelData.title);wrapMode:Text.Wrap;maximumLineCount:root.library?1:3;lineHeight:1.16;textFormat:Text.StyledText;elide:Text.ElideRight;font.pixelSize:15;color:Theme.ink}
                    Label {Layout.fillWidth:true;text:root.library?((root.tools.aliases[modelData.id]?"/"+root.tools.aliases[modelData.id]+"  ":"")+modelData.group+" · "+modelData.text):root.marked(modelData.detail);textFormat:root.library?Text.PlainText:Text.StyledText;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:13;visible:!!text}
                }
                MoveGrip{rail:searchActions;objectName:"searchMove"+resultRow.index}
                GlassButton {visible:root.library;text:"编辑";onClicked:{root.snippetId=modelData.id;name.text=modelData.title;alias.text=root.tools.aliases[modelData.id]||"";aliasError.text="";group.text=modelData.group;body.text=modelData.text;edit.open()}}
                GlassButton {
                    quiet:!root.library;accent:!root.library;padding:5;text:root.connecting?"关联":root.library||["常用","剪贴板","记忆窗格"].includes(modelData.kind)?"复制":"打开"
                    onClicked:{
                        if(root.library) backend.copyClip(modelData.text)
                        else root.openOrLink(modelData)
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
