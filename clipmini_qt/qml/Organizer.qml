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
    signal knowledgeRequested()
    readonly property string searchText:query.text
    objectName:"globalSearchPage"
    property var tools:backend.tools
    property string snippetId:""
    property bool library:section==="常用语"
    property var results:[]
    LazySurface{id:preview;owner:root;factory:Component{SearchPreview{onOpenResult:(kind,key)=>root.navigate(kind,key)}}}
    function showPreview(row){if(row)preview.present(row,query.text)}
    function refreshNow(){delay.stop();refresh()}

    function refresh(){
        if(visible&&section==="全局搜索"){
            let rows=tools.search(query.text,scope)
            let rank=new Map((tools.readPlacement("search-order:"+query.text.trim()).order||[]).map((k,i)=>[k,i]))
            if(rank.size)rows.sort((a,b)=>(rank.get(a.sortKey)??999999)-(rank.get(b.sortKey)??999999))
            results=rows
        }
    }
    onSectionChanged:{
        if(section!=="全局搜索"){results=[];scope="全部"}
        Qt.callLater(refresh)
    }
    onScopeChanged:if(visible)Qt.callLater(refresh)
    onVisibleChanged:if(!visible){delay.stop();preview.close();results=[]}else Qt.callLater(refresh)
    Connections {target:backend;function onChanged(){if(root.visible)root.refresh()}}
    Connections {target:backend.notebook;function onChanged(){if(root.visible&&root.section==="全局搜索")root.refresh()}}
    RowLayout{
        Layout.fillWidth:true;spacing:6
        GlassField{
            id:query;objectName:"globalSearchInput";Accessible.name:"全局搜索输入";Layout.fillWidth:true;Layout.minimumWidth:90
            placeholderText:root.library?"搜索标题、分类和正文":"搜索所有本机内容…"
            onTextChanged:delay.restart()
            Keys.onDownPressed:event=>{if(matches.count){matches.currentIndex=Math.min(matches.count-1,matches.currentIndex+1);matches.positionViewAtIndex(matches.currentIndex,ListView.Contain);event.accepted=true}}
            Keys.onUpPressed:event=>{if(matches.count){matches.currentIndex=Math.max(0,matches.currentIndex-1);matches.positionViewAtIndex(matches.currentIndex,ListView.Contain);event.accepted=true}}
            onAccepted:if(!root.library){if(delay.running)root.refreshNow();if(matches.count)root.showPreview(matches.model[Math.max(0,matches.currentIndex)])}
            Timer{id:delay;interval:160;onTriggered:root.refresh()}
        }
        GlassButton{objectName:"searchClear";visible:!!query.text;text:"×";quiet:true;implicitWidth:29;Accessible.name:"清空搜索";onClicked:{query.clear();query.forceActiveFocus()}}
        GlassChoice{objectName:"searchCategory";visible:!root.library;model:["全部","记录","待办","剪贴板","常用","灵机一动","备忘录"];currentIndex:model.indexOf(root.scope);Layout.preferredWidth:root.width<540?94:108;onActivated:root.scope=currentText}
        GlassButton{objectName:"knowledgeEntry";visible:!root.library;text:"资料问答";quiet:true;onClicked:root.knowledgeRequested()}
        GlassButton{visible:root.library;text:"新建";accent:true;onClicked:{root.snippetId="";name.clear();alias.clear();aliasError.text="";group.clear();body.clear();edit.open()}}
    }
    RowLayout{
        visible:!root.library;Layout.fillWidth:true;height:18;spacing:6
        Label{text:query.text.trim()?"搜索结果":"最近内容";font.pixelSize:12;font.bold:true;color:Theme.ink}
        Label{text:"显示 "+matches.count+" 条";color:Theme.secondary;font.pixelSize:11}
        Item{Layout.fillWidth:true}
        Label{visible:root.width>=560;text:"点击预览 · ↑↓ 回车";font.pixelSize:11;color:Theme.hint}
    }
    property string scope:"全部"
    ListView {
        id:matches;objectName:"globalSearchResults"
        property var orderBoard:HoldOrder{host:matches}
        ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
        Label{visible:root.section==="全局搜索" && !matches.count;anchors.centerIn:parent;color:Theme.secondary;text:query.text.trim()?"没有匹配结果，试试其他关键词或分类":"输入关键词查找内容"}
        onModelChanged:{currentIndex=count?0:-1;positionViewAtBeginning()}
        Layout.fillWidth:true; Layout.fillHeight:true;spacing:2;clip:true;currentIndex:-1
        model:root.library?root.tools.snippets.filter(r=>(r.title+r.group+r.text).toLowerCase().includes(query.text.toLowerCase())):root.results
        delegate:Rectangle {
            required property var modelData
            id:resultRow
            required property int index
            z:searchActions.moving?10:1
            transform:OrderShift{rail:searchActions}
            width:ListView.view.width-6;height:root.library?70:56;radius:10
            color:root.library?"transparent":hit.hovered||matches.currentIndex===index&&query.activeFocus?Theme.hover:Theme.card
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
                tools:resultRow.modelData.kind==="剪贴板"?["预览","复制","收藏","贴桌面"]:["预览","打开","复制","转记录","转待办","贴桌面"].filter(t=>!(resultRow.modelData.kind==="待办"&&t==="转待办")&&!(resultRow.modelData.kind==="记录"&&t==="转记录")&&!(resultRow.modelData.kind==="常用"&&t==="打开"))
                onAction:label=>{
                    let r=resultRow.modelData
                    if(label==="预览"){root.showPreview(r);return}
                    if(label==="打开"){root.navigate(r.kind,r.value);return}
                    let v=root.tools.resultText(r.kind,r.value)
                    if(!v){backend.tools.message("原内容已移除或为空");return}
                    if(label==="复制")backend.copyClip(v)
                    else if(label==="收藏")backend.memory.collect(v)
                    else if(label==="贴桌面"){let a=root.tools.clipArea();backend.desktopPins.pinClip(v,"",a.cx,a.cy)}
                    else root.tools.transfer(label==="转待办"?"tasks":"notes",v)
                }
            }
            EntryRule{visible:root.library}
            RowLayout{
                anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:9;anchors.topMargin:4;anchors.bottomMargin:4;spacing:8;opacity:1-searchActions.openFraction
                Rectangle{
                    visible:!root.library;Layout.preferredWidth:54;Layout.preferredHeight:23;radius:6
                    color:modelData.kind==="待办"?Theme.pinButton:Theme.field
                    Label{anchors.centerIn:parent;text:resultRow.modelData.kind||"";font.pixelSize:11;font.weight:Font.Medium;color:resultRow.modelData.kind==="待办"?Theme.success:Theme.accent}
                }
                ColumnLayout{
                    id:summary;spacing:2;Layout.fillWidth:true;Layout.minimumWidth:0
                    SearchMark{objectName:"searchResultTitle"+resultRow.index;Layout.fillWidth:true;plain:modelData.title||"";needle:query.text;font.pixelSize:14;font.weight:Font.Medium}
                    SearchMark{
                        objectName:"searchResultDetail"+resultRow.index;Layout.fillWidth:true
                        plain:root.library?((root.tools.aliases[modelData.id]?"/"+root.tools.aliases[modelData.id]+"  ":"")+modelData.group+" · "+modelData.text):[modelData.detail,modelData.preview].filter(Boolean).join(" · ")
                        needle:query.text;color:Theme.secondary;font.pixelSize:11
                    }
                    TapHandler{enabled:!root.library&&!searchActions.moving&&!searchActions.reveal;onTapped:{matches.currentIndex=resultRow.index;root.showPreview(resultRow.modelData)}}
                }
                MoveGrip{rail:searchActions;objectName:"searchActionGrip"+resultRow.index;implicitWidth:25;implicitHeight:29}
                GlassButton{visible:root.library;text:"编辑";onClicked:{root.snippetId=modelData.id;name.text=modelData.title;alias.text=root.tools.aliases[modelData.id]||"";aliasError.text="";group.text=modelData.group;body.text=modelData.text;edit.open()}}
                GlassButton{
                    objectName:"searchOpen"+resultRow.index;quiet:true;text:root.library||["常用","剪贴板"].includes(modelData.kind)?"复制":"打开"
                    implicitHeight:28;padding:5;font.pixelSize:12
                    onClicked:if(root.library)backend.copyClip(modelData.text);else root.navigate(modelData.kind,modelData.value)
                }
            }
        }
    }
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
