import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
ColumnLayout {
    id:desk
    required property var host
    readonly property var db:backend.notebook
    readonly property bool memo:host.section==="备忘录"
    property var current:({})
    property bool loading:false
    property bool dirty:false
    property string status:""
    property bool detail:false
    property bool editingMemo:false
    function plainText(){return editingMemo?db.plain(body.textDocument):body.text}
    function inspect(row){
        if(!save())return
        choose(row);detail=true;Qt.callLater(beginEdit)
    }
    function finish(){
        if(!save())return
        choose({})
        detail=false
        search.forceActiveFocus()
    }
    Shortcut{sequence:"Escape";enabled:desk.visible && !!desk.current.uid && (desk.detail||desk.memo) && !picker.visible;onActivated:desk.finish()}
    function beginEdit(){
        body.forceActiveFocus()
        body.cursorPosition=body.length
    }
    function save(){
        if(!dirty)return true
        let data=Object.assign({},current,{title:titleEdit.text,body:plainText(),rich:editingMemo?body.text:"",group:folder.text.trim(),tags:tags.text.trim()})
        let key=db.put(data)
        if(!key){status="未保存，请检查磁盘";return false}
        current=Object.assign({},data,{uid:key})
        dirty=false;status="已保存到本机"
        return true
    }
    function choose(row){
        if(!save())return
        loading=true
        current=row
        titleEdit.text=row.title||"";editingMemo=!!row.book;body.text=editingMemo?(row.rich||db.legacy(row.body||"")):(row.body||"");folder.text=row.group||"";tags.text=row.tags||""
        body.cursorPosition=0
        status="";loading=false
    }
    function touch(){if(!loading && current.uid){dirty=true;delay.restart()}}
    function change(fields){
        if(!save())return
        current=Object.assign({},current,fields);touch();save()
    }
    function create(){
        if(!save())return
        search.clear();scope.currentIndex=0;groups.currentIndex=0
        let key=db.put({book:memo,kind:memo?"笔记":"文字"})
        if(key){detail=true;choose(db.rows.find(r=>r.uid===key));Qt.callLater(beginEdit)}
    }
    function refresh(){
        if(!visible || !save())return
        detail=false;search.clear();scope.currentIndex=0;groups.currentIndex=0
        choose(db.rows.find(r=>r.book===memo&&!r.trash)||{})
    }
    onVisibleChanged:if(visible)Qt.callLater(refresh);else save()
    onMemoChanged:Qt.callLater(refresh)
    Component.onCompleted:Qt.callLater(refresh)
    Timer{id:delay;interval:450;onTriggered:desk.save()}
    Connections{target:Qt.application;function onAboutToQuit(){desk.save()}}
    Connections{
        target:desk.db
        function onNotice(value){
            tipText.text=value;tip.show();dismiss.restart()
            if(desk.visible&&!desk.memo&&!desk.current.uid)desk.refresh()
        }
    }
    Window{
        id:tip;flags:Qt.ToolTip|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus|Qt.WindowStaysOnTopHint
        width:288;height:46;color:"transparent";x:(Screen.width-width)/2;y:64
        Rectangle{anchors.fill:parent;radius:18;color:Theme.sheet;border.color:Theme.stroke
            Label{id:tipText;anchors.centerIn:parent;color:Theme.ink}}
        Timer{id:dismiss;interval:1800;onTriggered:tip.hide()}
    }
    RowLayout{
        GlassField{id:search;Layout.fillWidth:true;placeholderText:"搜索标题、正文、标签或附件"}
        GlassChoice{id:scope;model:desk.memo?["全部","置顶","有附件","最近删除"]:["全部","置顶","有附件","最近删除","文字","图片","文件","链接"]}
        GlassButton{visible:!desk.memo;text:"常用语";quiet:true;onClicked:if(desk.save())desk.host.section="常用语"}
        GlassButton{objectName:"newPaper";accent:true;text:desk.memo?"＋ 新建备忘录":"＋ 记灵感";onClicked:desk.create()}
    }
    RowLayout{
        visible:!desk.memo
        GlassButton{visible:desk.detail;text:"‹ 全部卡片";onClicked:desk.finish()}
        GlassButton{visible:desk.detail;text:"添加附件";onClicked:picker.open()}
        GlassChoice{visible:!desk.detail&&groups.model.length>1;model:groups.model;currentIndex:groups.currentIndex;onActivated:i=>groups.currentIndex=i}
        Label{Layout.fillWidth:true;text:"选中内容按 "+backend.services.sparkHotkey+" 自动收集";elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:12}
        GlassButton{quiet:true;text:"收集剪贴板";onClicked:if(!desk.db.collect())desk.status="没有可收集的内容"}
    }
    Item{
        id:stage
        Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0;Layout.preferredWidth:420
        GridView{
            anchors.fill:parent
            id:wall;objectName:"sparkWall";visible:!desk.memo&&!desk.detail
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            model:visible?list.model:[]
            cellWidth:Math.max(1,(width-8)/Math.max(1,Math.floor((width-8)/216)));cellHeight:226
            ScrollBar.vertical:ScrollBar{}
            Label{anchors.centerIn:parent;visible:!wall.count;text:"暂无卡片 · 选中内容按 "+backend.services.sparkHotkey;color:Theme.secondary}
            delegate:Item{
                id:tileCard;required property var modelData
                width:wall.cellWidth;height:wall.cellHeight
                readonly property var first:modelData.links.length?modelData.links[0]:null
                readonly property bool photo:!!first && !!first.image
                readonly property bool file:!!first && first.url.startsWith("file:")
                Rectangle{
                    anchors.fill:parent;anchors.margins:5;radius:18
                    color:Theme.card;border.color:hit.containsMouse?Theme.accent:Theme.stroke
                    ColumnLayout{
                        anchors.fill:parent;anchors.margins:13;spacing:6
                        RowLayout{
                            Label{color:Theme.accent;font.pixelSize:12;font.bold:true;text:(tileCard.modelData.star?"★  ":"")+(tileCard.photo?"图片":tileCard.modelData.kind)+(tileCard.modelData.links.length>1?"  ·  "+tileCard.modelData.links.length+" 项":"")}
                            Label{Layout.fillWidth:true;elide:Text.ElideRight;Layout.rightMargin:56;text:Qt.formatDateTime(new Date(tileCard.modelData.stamp),"MM/dd hh:mm");color:Theme.secondary;font.pixelSize:11}
                        }
                        Rectangle{
                            Layout.fillWidth:true;Layout.fillHeight:true;radius:10;color:tileCard.file?Theme.field:"transparent"
                            Image{
                                id:thumb;objectName:"sparkThumbnail";anchors.fill:parent;anchors.margins:tileCard.photo?3:24
                                source:tileCard.photo?tileCard.first.url:tileCard.file?desk.db.iconFor(tileCard.first.url):""
                                fillMode:Image.PreserveAspectFit;sourceSize.width:440;sourceSize.height:300;asynchronous:true;autoTransform:true
                            }
                            Label{
                                visible:!tileCard.file||thumb.status===Image.Error||!thumb.source.toString()
                                anchors.fill:parent;verticalAlignment:Text.AlignVCenter
                                text:tileCard.file?"原文件不可用":tileCard.modelData.body||(tileCard.first?tileCard.first.url:"空白灵感")
                                textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:5;elide:Text.ElideRight
                                color:tileCard.first?Theme.accent:Theme.ink;font.pixelSize:15
                            }
                        }
                        Label{Layout.fillWidth:true;elide:Text.ElideMiddle;textFormat:Text.PlainText;font.bold:true;color:Theme.ink;text:tileCard.modelData.title||tileCard.modelData.group||tileCard.modelData.tags||"随手记"}
                    }
                    MouseArea{
                        id:hit;objectName:"sparkHit";anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                        onClicked:if(tileCard.first)single.restart();else desk.inspect(tileCard.modelData)
                        onDoubleClicked:{single.stop();if(tileCard.first&&!desk.db.reveal(tileCard.first.url))desk.db.notice("无法打开，请检查原文件路径")}
                        Timer{id:single;interval:Qt.styleHints.mouseDoubleClickInterval;onTriggered:desk.inspect(tileCard.modelData)}
                    }
                    GlassButton{objectName:"editSpark";anchors.top:parent.top;anchors.right:parent.right;anchors.margins:6;text:"编辑";quiet:true;onClicked:desk.inspect(tileCard.modelData)}
                }
            }
        }
        ColumnLayout{
            id:rail;visible:desk.memo
            width:Math.min(210,stage.width*.29);height:stage.height
            GlassChoice{id:groups;visible:model.length>1;Layout.fillWidth:true
                model:["分类筛选 · 全部"].concat([...new Set(desk.db.rows.filter(r=>r.book===desk.memo&&r.group).map(r=>r.group))].sort())}
            ListView{
                id:list;Layout.fillWidth:true;Layout.fillHeight:true;spacing:5;clip:true
                model:desk.db.rows.filter(r=>r.book===desk.memo && r.trash===(scope.currentIndex===3) && (scope.currentIndex!==1||r.star) && (scope.currentIndex!==2||r.links.length>0) && (scope.currentIndex<4||r.kind===scope.currentText) && (groups.currentIndex<=0||r.group===groups.currentText) && [r.title,r.body,r.tags,r.group,r.links.map(a=>a.name).join(" ")].join(" ").toLowerCase().includes(search.text.toLowerCase().trim()))
                ScrollBar.vertical:ScrollBar{}
                Label{anchors.centerIn:parent;visible:!list.count;text:"暂无内容";color:Theme.secondary}
                delegate:Rectangle{
                    id:tile;required property var modelData;width:list.width;height:85;radius:14
                    color:desk.current.uid===modelData.uid?Theme.highlight:Theme.card
                    ColumnLayout{anchors.fill:parent;anchors.margins:11;spacing:3
                        Label{Layout.fillWidth:true;color:Theme.ink;font.bold:true;textFormat:Text.PlainText;elide:Text.ElideRight;text:(tile.modelData.star?"★  ":"")+(tile.modelData.title||tile.modelData.body.split("\n")[0]||"未命名")}
                        Label{Layout.fillWidth:true;color:Theme.secondary;textFormat:Text.PlainText;elide:Text.ElideRight;text:tile.modelData.body.replace(/\s+/g," ")||tile.modelData.tags||"空白"}
                        Label{Layout.fillWidth:true;color:Theme.accent;font.pixelSize:11;elide:Text.ElideRight;textFormat:Text.PlainText;text:Qt.formatDateTime(new Date(tile.modelData.stamp),"MM/dd hh:mm")+"   "+(tile.modelData.group||tile.modelData.kind)}
                    }
                    MouseArea{anchors.fill:parent;onClicked:{desk.choose(tile.modelData);Qt.callLater(desk.beginEdit)}}
                }
            }
        }
        Rectangle{
            visible:desk.memo||desk.detail;x:desk.memo?rail.width+10:0;width:stage.width-x;height:stage.height;color:Theme.card;radius:19
            GlassButton{anchors.centerIn:parent;visible:!desk.current.uid;text:"点击开始书写";onClicked:desk.create()}
            ColumnLayout{
                visible:!!desk.current.uid;anchors.fill:parent;anchors.margins:14;spacing:8
                RowLayout{
                    GlassField{id:titleEdit;Layout.minimumWidth:35;Layout.preferredWidth:100;objectName:"paperTitle";Layout.fillWidth:true;placeholderText:"标题";font.pixelSize:18;font.bold:true;onTextEdited:desk.touch()}
                    GlassButton{text:desk.current.star?"取消置顶":"置顶";quiet:true;onClicked:desk.change({star:!desk.current.star})}
                    
                    GlassButton{objectName:"finishPaper";accent:true;text:"完成";onClicked:desk.finish()}
                    GlassButton{objectName:"closePaper";text:"×";font.pixelSize:20;Accessible.name:"保存并关闭";ToolTip.visible:hovered;ToolTip.text:"保存并关闭 · Esc";quiet:true;onClicked:desk.finish()}
                }
                RowLayout{
                    GlassField{id:folder;Layout.preferredWidth:100;Layout.fillWidth:true;placeholderText:"分类（可选）";onTextEdited:desk.touch()}
                    GlassField{id:tags;Layout.preferredWidth:100;Layout.fillWidth:true;placeholderText:"#标签";onTextEdited:desk.touch()}
                }
                Flow{
                    visible:desk.memo
                    Layout.fillWidth:true;Layout.preferredWidth:240;Layout.preferredHeight:implicitHeight
                    Repeater{
                        model:["撤销","重做","标题","正文","粗体","斜体","下划线","划线","列表","编号","清单","表格","附件"]
                        GlassButton{
                            required property string modelData
                            objectName:"format"+modelData
                            text:({"粗体":"B","斜体":"I","下划线":"U","划线":"S"})[modelData]||modelData
                            font.bold:modelData==="粗体";font.italic:modelData==="斜体"
                            font.underline:modelData==="下划线";font.strikeout:modelData==="划线"
                            quiet:true;leftPadding:7;rightPadding:7;focusPolicy:Qt.NoFocus
                            ToolTip.visible:hovered;ToolTip.text:modelData==="清单"?"切换当前行的勾选状态":modelData
                            onClicked:{
                                if(modelData==="附件"){picker.open();return}
                                if(modelData==="撤销"){body.undo();body.forceActiveFocus();return}
                                if(modelData==="重做"){body.redo();body.forceActiveFocus();return}
                                let a=body.selectionStart,b=body.selectionEnd
                                let pos=desk.db.style(body.textDocument,a,b,modelData)
                                body.forceActiveFocus()
                                if(a!==b && ["标题","正文","粗体","斜体","下划线","划线"].includes(modelData))body.select(a,b)
                                else body.cursorPosition=pos
                                desk.touch()
                            }
                        }
                    }
                }
                ScrollView{id:paperScroll;Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:80;Layout.preferredHeight:160;Layout.preferredWidth:220;contentWidth:availableWidth;clip:true;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                    TextArea{id:body;width:paperScroll.availableWidth;height:Math.max(paperScroll.availableHeight,contentHeight+24);padding:12;activeFocusOnPress:true;readOnly:false;objectName:"paperBody";wrapMode:TextEdit.Wrap;selectByMouse:true;persistentSelection:true;color:Theme.ink;font.pixelSize:16
                        textFormat:desk.editingMemo?TextEdit.RichText:TextEdit.PlainText
                        placeholderText:desk.memo?"开始书写…":"记下这一刻的想法…"
                        onTextChanged:desk.touch();background:Rectangle{radius:12;color:Theme.sheet;border.color:body.activeFocus?Theme.ring:Theme.outline}
                    }
                }
                ListView{
                    Layout.fillWidth:true;Layout.preferredHeight:count?72:0;orientation:ListView.Horizontal;clip:true;spacing:6
                    model:desk.current.links||[]
                    delegate:Rectangle{
                        id:att;required property int index;required property var modelData;width:160;height:68;radius:9;color:Theme.field
                        RowLayout{anchors.fill:parent;anchors.margins:5
                            Image{source:att.modelData.image?att.modelData.url:desk.db.iconFor(att.modelData.url);visible:!!source.toString();sourceSize.width:96;Layout.preferredWidth:44;Layout.preferredHeight:48;fillMode:Image.PreserveAspectFit;asynchronous:true}
                            Label{Layout.rightMargin:25;text:att.modelData.name;textFormat:Text.PlainText;Layout.fillWidth:true;elide:Text.ElideMiddle;color:Theme.accent}
                        }
                        MouseArea{anchors.fill:parent;onDoubleClicked:if(!desk.db.reveal(att.modelData.url))desk.status="无法打开原路径"}
                        GlassButton{anchors.right:parent.right;anchors.top:parent.top;text:"×";quiet:true;width:28;leftPadding:2;rightPadding:2;ToolTip.visible:hovered;ToolTip.text:"移除附件，保留原文件";onClicked:{let a=desk.current.links.slice();a.splice(att.index,1);desk.change({links:a})}}
                    }
                }
                RowLayout{
                    Label{Layout.fillWidth:true;elide:Text.ElideRight;text:desk.dirty?"保存中…":desk.status||"仅保存在本机";color:Theme.secondary;font.pixelSize:11}
                    GlassButton{text:desk.current.trash?"恢复":"删除";quiet:true;onClicked:{desk.change({trash:!desk.current.trash});if(!desk.dirty)desk.finish()}}
                    GlassButton{quiet:true;text:"复制";onClicked:backend.copyClip(desk.plainText()||desk.current.links.map(r=>r.url).join("\n"))}
                    GlassButton{quiet:true;text:desk.memo?"加入今日记录":"转为备忘录";onClicked:{
                        if(!desk.save())return
                        if(desk.memo)backend.tools.transfer("notes",[titleEdit.text,desk.plainText()].join("\n"))
                        else{desk.change({book:true});if(!desk.dirty)desk.host.section="备忘录"}
                    }}
                }
            }
            DropArea{anchors.fill:parent;enabled:!!desk.current.uid;onDropped:e=>{
                let links=desk.db.files(e.urls)
                if(links.length && (e.supportedActions & Qt.CopyAction)){desk.change({links:desk.current.links.concat(links)});e.accept(Qt.CopyAction)}
            }}
        }
    }
    FileDialog{id:picker;fileMode:FileDialog.OpenFiles;onAccepted:desk.change({links:desk.current.links.concat(desk.db.files(selectedFiles))})}
}