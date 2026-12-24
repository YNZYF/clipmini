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
    signal resetView()
    function save(){
        if(!dirty)return true
        let data=Object.assign({},current,{title:titleEdit.text,body:body.text,group:folder.text.trim(),tags:tags.text.trim()})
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
        titleEdit.text=row.title||"";body.text=row.body||"";folder.text=row.group||"";tags.text=row.tags||""
        rendered.checked=false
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
        if(key){choose(db.rows.find(r=>r.uid===key));body.forceActiveFocus()}
    }
    function refresh(){
        if(!visible || !save())return
        search.clear();scope.currentIndex=0;groups.currentIndex=0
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
        function onPrompt(){quick.show();quick.raise();quick.requestActivate();draft.forceActiveFocus()}
    }
    Window{
        id:tip;flags:Qt.ToolTip|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus|Qt.WindowStaysOnTopHint
        width:288;height:46;color:"transparent";x:(Screen.width-width)/2;y:64
        Rectangle{anchors.fill:parent;radius:18;color:Theme.sheet;border.color:Theme.stroke
            Label{id:tipText;anchors.centerIn:parent;color:Theme.ink}}
        Timer{id:dismiss;interval:1800;onTriggered:tip.hide()}
    }
    Window{
        id:quick;flags:Qt.Tool|Qt.WindowStaysOnTopHint;title:"灵机一动";width:420;height:205;color:Theme.sheet
        ColumnLayout{anchors.fill:parent;anchors.margins:14
            TextArea{id:draft;Layout.fillWidth:true;Layout.fillHeight:true;placeholderText:"记下刚刚的想法…";color:Theme.ink;wrapMode:TextEdit.Wrap;Keys.onEscapePressed:quick.hide()
                background:Rectangle{color:Theme.field;radius:12}}
            RowLayout{Label{text:"Ctrl + Enter 保存";color:Theme.secondary}
                Item{Layout.fillWidth:true}
                GlassButton{accent:true;text:"收集";onClicked:quick.commit()}}
        }
        function commit(){if(draft.text.trim() && desk.db.put({body:draft.text})){draft.clear();hide();desk.db.notice("已保存灵感")}}
        Shortcut{sequence:"Ctrl+Return";enabled:quick.active;onActivated:quick.commit()}
    }
    RowLayout{
        GlassField{id:search;Layout.fillWidth:true;placeholderText:"搜索标题、正文、标签或附件"}
        GlassChoice{id:scope;model:desk.memo?["全部","置顶","有附件","最近删除"]:["全部","置顶","有附件","最近删除","文字","图片","文件","链接"]}
        GlassButton{visible:!desk.memo;text:"常用语";quiet:true;onClicked:if(desk.save())desk.host.section="常用语"}
        GlassButton{accent:true;text:desk.memo?"＋ 新建备忘录":"＋ 记灵感";onClicked:desk.create()}
    }
    RowLayout{
        visible:!desk.memo
        Label{Layout.fillWidth:true;text:"选中后按 "+backend.services.sparkHotkey+" 收集 · 会更新剪贴板";elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:12}
        GlassButton{quiet:true;text:"收集剪贴板";onClicked:if(!desk.db.collect())desk.status="没有可收集的内容"}
    }
    RowLayout{
        Layout.fillWidth:true;Layout.fillHeight:true;spacing:12
        ColumnLayout{
            Layout.preferredWidth:Math.min(225,desk.width*.31);Layout.fillHeight:true
            GlassChoice{id:groups;Layout.fillWidth:true
                model:["所有文件夹"].concat([...new Set(desk.db.rows.filter(r=>r.book===desk.memo&&r.group).map(r=>r.group))].sort())}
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
                    MouseArea{anchors.fill:parent;onClicked:desk.choose(tile.modelData)}
                }
            }
        }
        Rectangle{
            Layout.fillWidth:true;Layout.fillHeight:true;color:Theme.card;radius:19
            Label{anchors.centerIn:parent;visible:!desk.current.uid;text:desk.memo?"新建备忘录，开始书写":"选中内容，按 "+backend.services.sparkHotkey+"";color:Theme.secondary}
            ColumnLayout{
                visible:!!desk.current.uid;anchors.fill:parent;anchors.margins:14;spacing:8
                RowLayout{
                    GlassField{id:titleEdit;Layout.fillWidth:true;placeholderText:"标题";font.pixelSize:18;font.bold:true;onTextEdited:desk.touch()}
                    GlassButton{text:desk.current.star?"取消置顶":"置顶";quiet:true;onClicked:desk.change({star:!desk.current.star})}
                    GlassButton{text:desk.current.trash?"恢复":"移入废纸篓";quiet:true;onClicked:{desk.change({trash:!desk.current.trash});if(!desk.dirty)desk.choose({})}}
                }
                RowLayout{
                    GlassField{id:folder;Layout.fillWidth:true;placeholderText:"文件夹";onTextEdited:desk.touch()}
                    GlassField{id:tags;Layout.fillWidth:true;placeholderText:"#标签";onTextEdited:desk.touch()}
                }
                Flow{
                    Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height
                    Repeater{
                        model:["标题","粗体","列表","清单","完成","表格"]
                        GlassButton{required property int index;required property string modelData;text:modelData;quiet:true;leftPadding:7;rightPadding:7
                            onClicked:{
                                rendered.checked=false
                                let a=body.selectionStart,b=body.selectionEnd,s=body.selectedText||""
                                if(index===4){
                                    let pos=body.text.lastIndexOf("\n",a-1)+1
                                    let line=body.text.slice(pos).split("\n")[0]
                                    let done=line.startsWith("- [x] ")
                                    if(done||line.startsWith("- [ ] "))body.remove(pos,pos+6)
                                    body.insert(pos,done?"- [ ] ":"- [x] ")
                                }else{
                                    let v=["## "+s,"**"+(s||"重点")+"**","- "+s,"- [ ] "+s,"","\n| 项目 | 说明 |\n|---|---|\n| 内容 | 备注 |\n"][index]
                                    body.remove(a,b);body.insert(a,v);body.cursorPosition=a+v.length
                                }
                                body.forceActiveFocus()
                            }}
                    }
                    GlassButton{text:"附件";quiet:true;onClicked:picker.open()}
                    GlassButton{id:rendered;text:checked?"编辑":"预览";checkable:true;quiet:true}
                }
                ScrollView{Layout.fillWidth:true;Layout.fillHeight:true;visible:!rendered.checked
                    TextArea{id:body;objectName:"paperBody";wrapMode:TextEdit.Wrap;selectByMouse:true;color:Theme.ink;font.pixelSize:16;textFormat:TextEdit.PlainText;placeholderText:"开始书写…";onTextChanged:desk.touch();background:Item{}}
                }
                ScrollView{Layout.fillWidth:true;Layout.fillHeight:true;visible:rendered.checked
                    TextArea{readOnly:true;wrapMode:TextEdit.Wrap;textFormat:TextEdit.MarkdownText;text:rendered.checked?body.text.replace(/</g,"&lt;").replace(/!\[/g,"["):"";color:Theme.ink;background:Item{}}}
                ListView{
                    Layout.fillWidth:true;Layout.preferredHeight:count?72:0;orientation:ListView.Horizontal;clip:true;spacing:6
                    model:desk.current.links||[]
                    delegate:Rectangle{
                        id:att;required property var modelData;width:160;height:68;radius:9;color:Theme.field
                        RowLayout{anchors.fill:parent;anchors.margins:5
                            Image{visible:att.modelData.image;source:visible?att.modelData.url:"";sourceSize.width:96;Layout.preferredWidth:44;Layout.preferredHeight:48;fillMode:Image.PreserveAspectFit;asynchronous:true}
                            Label{text:att.modelData.name;textFormat:Text.PlainText;Layout.fillWidth:true;elide:Text.ElideMiddle;color:Theme.accent}
                        }
                        MouseArea{anchors.fill:parent;onClicked:if(!desk.db.reveal(att.modelData.url))desk.status="无法打开原路径"}
                    }
                }
                RowLayout{
                    Label{Layout.fillWidth:true;elide:Text.ElideRight;text:desk.dirty?"保存中…":desk.status||"仅保存在本机";color:Theme.secondary;font.pixelSize:11}
                    GlassButton{quiet:true;text:"复制";onClicked:backend.copyClip(body.text||desk.current.links.map(r=>r.url).join("\n"))}
                    GlassButton{quiet:true;text:desk.memo?"加入今日记录":"转为备忘录";onClicked:{
                        if(!desk.save())return
                        if(desk.memo)backend.tools.transfer("notes",[titleEdit.text,body.text].join("\n"))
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