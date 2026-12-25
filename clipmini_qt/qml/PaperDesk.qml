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
    property bool collecting:false
    property bool expanded:false
    property bool meta:false
    property var dragRow:null
    property var pending:null
    property var photos:[]
    property int picked:-1
    property int density:0
    function updateImages(){
        photos=editingMemo && current.uid?db.pictures(body.textDocument):[]
    }
    Timer{id:images;interval:30;onTriggered:desk.updateImages()}
    function photo(url){
        let p=db.insertPhoto(body.textDocument,body.selectionStart,body.selectionEnd,Math.floor(body.width-32),url)
        if(p<0){db.notice("图片不可用或尺寸过大");return false}
        body.cursorPosition=p;touch();images.restart();return true
    }
    function include(row,pos){
        if(!current.uid)create()
        if(!current.uid)return
        body.forceActiveFocus()
        body.cursorPosition=Math.max(0,Math.min(pos,body.length))
        let txt=[row.title,row.body].filter((x,i,a)=>x && a.indexOf(x)===i && !row.links.some(l=>l.name===x)).join("\n")
        if(txt){
            let start=body.cursorPosition
            body.insert(start,(start?"<br>":"")+txt.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/\n/g,"<br>"))
        }
        let links=[]
        for(let a of row.links){
            if(a.image && photo(a.url))continue
            if(!current.links.some(l=>l.url===a.url))links.push(a)
        }
        if(links.length)current=Object.assign({},current,{links:current.links.concat(links)})
        touch();save()
    }
    function track(item,e,row){
        dragRow=row
        let p=item.mapToItem(desk,e.x,e.y)
        ghost.x=p.x+10;ghost.y=p.y+9
        if(memo && current.uid){
            let b=item.mapToItem(body,e.x,e.y)
            if(b.x>=0&&b.x<body.width)body.cursorPosition=body.positionAt(b.x,b.y)
        }
    }
    function release(item,e){
        let row=dragRow;dragRow=null
        if(!row)return
        if(memo){
            let point=item.mapToItem(paperScroll,e.x,e.y)
            if(paperScroll.contains(point)){
                let b=item.mapToItem(body,e.x,e.y)
                include(row,body.positionAt(b.x,b.y))
            }else if(!current.uid && sheet.contains(item.mapToItem(sheet,e.x,e.y)))include(row,0)
        }else{
            let target=host.memoTarget
            if(target&&target.contains(item.mapToItem(target,e.x,e.y))){
                pending=row;host.section="备忘录"
            }
        }
    }
    Rectangle{
        id:ghost;visible:!!desk.dragRow;z:500;width:145;height:38;radius:12;color:Theme.selected
        Label{anchors.centerIn:parent;color:"white";text:desk.memo?"松开插入正文":"拖至左侧「备忘录」"}
    }
    function trash(row){
        if(!save())return
        if(db.put(Object.assign({},row,{trash:!row.trash}))){
            if(current.uid===row.uid)choose({})
            db.notice(row.trash?"已恢复":"已移到最近删除")
        }
    }
    function adjust(pos,target,w){
        let n=db.adjustPhoto(body.textDocument,pos,target,w)
        if(n>=0){picked=-1;body.cursorPosition=n;touch();images.restart()}
    }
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
        picked=-1;meta=false;photos=[]
        current=row
        titleEdit.text=row.title||"";editingMemo=!!row.book;body.text=editingMemo?(row.rich||db.legacy(row.body||"")):(row.body||"");folder.text=row.group||"";tags.text=row.tags||""
        body.cursorPosition=0
        status="";loading=false;images.restart()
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
        collecting=false;expanded=false;detail=false;search.clear();scope.currentIndex=0;groups.currentIndex=0
        if(memo&&pending){
            let row=pending;pending=null;create();include(row,0)
        }else choose(db.rows.find(r=>r.book===memo&&!r.trash)||{})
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
        GlassButton{visible:desk.memo;text:desk.expanded?"显示列表":"专注";quiet:true;onClicked:desk.expanded=!desk.expanded}
        GlassButton{visible:!desk.memo;text:desk.density?"紧凑":"舒展";quiet:true;onClicked:desk.density=1-desk.density}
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
            cellWidth:Math.max(1,(width-8)/Math.max(1,Math.floor((width-8)/(desk.density?216:170))))
            cellHeight:desk.density?174:138
            ScrollBar.vertical:ScrollBar{}
            Label{anchors.centerIn:parent;visible:!wall.count;text:"暂无卡片 · 选中内容按 "+backend.services.sparkHotkey;color:Theme.secondary}
            delegate:Item{
                id:tileCard;required property int index;required property var modelData
                width:wall.cellWidth;height:wall.cellHeight
                readonly property var first:modelData.links.length?modelData.links[0]:null
                readonly property bool photo:!!first && !!first.image
                readonly property bool file:!!first && first.url.startsWith("file:")
                readonly property int hue:(index+Math.floor(index/Math.max(1,Math.round((wall.width-8)/width))))%7
                readonly property color tone:["#96621f","#23685e","#425e99","#99534c","#6b5389","#597436","#8f4869"][hue]
                Rectangle{
                    anchors.fill:parent;anchors.margins:5;radius:14
                    color:Theme.dark?Qt.tint(Theme.sheet,Qt.rgba(tileCard.tone.r,tileCard.tone.g,tileCard.tone.b,.38)):["#fff0cc","#d9f3e9","#e1ebff","#ffe2d9","#efe6fb","#e7f1d3","#fbe3ee"][tileCard.hue]
                    border.color:hit.containsMouse?tileCard.tone:"transparent"
                    ColumnLayout{
                        anchors.fill:parent;anchors.margins:11;spacing:4
                        RowLayout{
                            Rectangle{width:6;height:6;radius:3;color:Theme.dark?Theme.ink:tileCard.tone}
                            Label{text:(tileCard.modelData.star?"★ ":"")+(tileCard.photo?"图片":tileCard.modelData.kind)+(tileCard.modelData.links.length>1?" · "+tileCard.modelData.links.length:"");color:Theme.dark?Theme.ink:tileCard.tone;font.pixelSize:11;font.bold:true}
                            Item{Layout.fillWidth:true}
                        }
                        RowLayout{
                            Layout.fillWidth:true;Layout.fillHeight:true;spacing:7
                            Image{
                                id:thumb;objectName:"sparkThumbnail";visible:tileCard.file && status!==Image.Error
                                Layout.preferredWidth:tileCard.photo?1:36;Layout.preferredHeight:tileCard.photo?1:36
                                Layout.fillWidth:tileCard.photo;Layout.fillHeight:tileCard.photo
                                source:tileCard.photo?tileCard.first.url:tileCard.file?desk.db.iconFor(tileCard.first.url):""
                                fillMode:Image.PreserveAspectFit;sourceSize.width:360;sourceSize.height:240;asynchronous:true;autoTransform:true
                            }
                            ColumnLayout{
                                visible:!tileCard.photo||thumb.status===Image.Error
                                Layout.fillWidth:true;Layout.fillHeight:true;spacing:3
                                Label{
                                    Layout.fillWidth:true;textFormat:Text.PlainText;color:Theme.ink
                                    text:tileCard.modelData.title||tileCard.modelData.body||"空白灵感"
                                    wrapMode:Text.Wrap;maximumLineCount:tileCard.modelData.title&&summary.visible?1:3;elide:Text.ElideRight
                                    font.pixelSize:14;font.weight:Font.DemiBold
                                }
                                Label{
                                    id:summary;visible:!!tileCard.modelData.title && !!text && text!==tileCard.modelData.title
                                    Layout.fillWidth:true;text:tileCard.modelData.body;textFormat:Text.PlainText
                                    color:Theme.secondary;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight;font.pixelSize:12
                                }
                                Item{Layout.fillHeight:true}
                            }
                        }
                        Label{Layout.fillWidth:true;color:Theme.dark?Theme.secondary:tileCard.tone;font.pixelSize:11;textFormat:Text.PlainText;elide:Text.ElideRight;text:Qt.formatDateTime(new Date(tileCard.modelData.stamp),"MM/dd  hh:mm")+"   "+(tileCard.modelData.group||tileCard.modelData.tags||"")}
                    }
                    MouseArea{
                        id:hit;objectName:"sparkHit";anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;preventStealing:true
                        property point origin
                        property bool moved:false
                        onPressed:e=>{origin=Qt.point(e.x,e.y);moved=false}
                        onPositionChanged:e=>{if(pressed && (moved||Math.hypot(e.x-origin.x,e.y-origin.y)>7)){moved=true;single.stop();desk.track(hit,e,tileCard.modelData)}}
                        onReleased:e=>{if(moved)desk.release(hit,e)}
                        onCanceled:desk.dragRow=null
                        onClicked:if(!moved){if(tileCard.first)single.restart();else desk.inspect(tileCard.modelData)}
                        onDoubleClicked:{single.stop();if(tileCard.first&&!desk.db.reveal(tileCard.first.url))desk.db.notice("无法打开，请检查原文件路径")}
                        Timer{id:single;interval:Qt.styleHints.mouseDoubleClickInterval;onTriggered:desk.inspect(tileCard.modelData)}
                    }
                    Row{
                        anchors.top:parent.top;anchors.right:parent.right;anchors.margins:4
                        GlassButton{objectName:"editSpark";text:"编辑";font.pixelSize:11;height:26;quiet:true;leftPadding:5;rightPadding:5;onClicked:desk.inspect(tileCard.modelData)}
                        GlassButton{objectName:"trashSpark";text:tileCard.modelData.trash?"恢复":"删除";font.pixelSize:11;height:26;quiet:true;leftPadding:5;rightPadding:5;onClicked:desk.trash(tileCard.modelData)}
                    }
                }
            }
        }
        ColumnLayout{
            id:rail;visible:desk.memo&&!desk.expanded
            width:Math.min(210,stage.width*.29);height:stage.height
            RowLayout{
                Layout.fillWidth:true
                GlassButton{text:"笔记";Layout.fillWidth:true;accent:!desk.collecting;quiet:desk.collecting;onClicked:desk.collecting=false}
                GlassButton{objectName:"showSparks";text:"灵感";Layout.fillWidth:true;accent:desk.collecting;quiet:!desk.collecting;onClicked:desk.collecting=true}
            }
            Label{visible:desk.collecting;text:"拖入正文或点按插入";font.pixelSize:11;color:Theme.secondary}
            GlassChoice{id:groups;visible:model.length>1;Layout.fillWidth:true
                model:["分类筛选 · 全部"].concat([...new Set(desk.db.rows.filter(r=>r.book===(desk.memo&&!desk.collecting)&&r.group).map(r=>r.group))].sort())}
            ListView{
                id:list;Layout.fillWidth:true;Layout.fillHeight:true;spacing:5;clip:true
                model:desk.collecting&&desk.memo?desk.db.rows.filter(r=>!r.book&&!r.trash&&[r.title,r.body,r.tags].join(' ').toLowerCase().includes(search.text.toLowerCase())):desk.db.rows.filter(r=>r.book===desk.memo && r.trash===(scope.currentIndex===3) && (scope.currentIndex!==1||r.star) && (scope.currentIndex!==2||r.links.length>0) && (scope.currentIndex<4||r.kind===scope.currentText) && (groups.currentIndex<=0||r.group===groups.currentText) && [r.title,r.body,r.tags,r.group,r.links.map(a=>a.name).join(" ")].join(" ").toLowerCase().includes(search.text.toLowerCase().trim()))
                ScrollBar.vertical:ScrollBar{}
                Label{anchors.centerIn:parent;visible:!list.count;text:"暂无内容";color:Theme.secondary}
                delegate:Rectangle{
                    id:tile;required property var modelData;width:list.width;height:74;radius:10
                    color:desk.current.uid===modelData.uid?Theme.highlight:desk.collecting?Theme.field:"transparent"
                    ColumnLayout{anchors.fill:parent;anchors.margins:11;spacing:3
                        Label{Layout.fillWidth:true;color:Theme.ink;font.bold:true;textFormat:Text.PlainText;elide:Text.ElideRight;text:(tile.modelData.star?"★  ":"")+(tile.modelData.title||tile.modelData.body.split("\n")[0]||"未命名")}
                        Label{Layout.fillWidth:true;color:Theme.secondary;textFormat:Text.PlainText;elide:Text.ElideRight;text:(tile.modelData.title?tile.modelData.body:tile.modelData.body.split("\n").slice(1).join(" ")).trim()||tile.modelData.tags||(tile.modelData.links.length?"附件 · "+tile.modelData.links.length:"")}
                        Label{Layout.fillWidth:true;color:Theme.accent;font.pixelSize:11;elide:Text.ElideRight;textFormat:Text.PlainText;text:Qt.formatDateTime(new Date(tile.modelData.stamp),"MM/dd hh:mm")+"   "+(tile.modelData.group||tile.modelData.kind)}
                    }
                    MouseArea{
                        id:sourceCard;objectName:"railCard";anchors.fill:parent;preventStealing:desk.collecting
                        property point origin
                        property bool moved:false
                        onPressed:e=>{origin=Qt.point(e.x,e.y);moved=false}
                        onPositionChanged:e=>{if(desk.collecting&&pressed&&(moved||Math.hypot(e.x-origin.x,e.y-origin.y)>6)){moved=true;desk.track(sourceCard,e,tile.modelData)}}
                        onReleased:e=>{if(moved)desk.release(sourceCard,e)}
                        onCanceled:desk.dragRow=null
                        onClicked:if(!moved){if(desk.collecting)desk.include(tile.modelData,body.cursorPosition);else{desk.choose(tile.modelData);Qt.callLater(desk.beginEdit)}}
                    }
                }
            }
        }
        Rectangle{
            id:sheet;visible:desk.memo||desk.detail;x:rail.visible?rail.width+10:0;width:stage.width-x;height:stage.height;color:Theme.dark?Theme.sheet:"#fdfefd";radius:16
            GlassButton{anchors.centerIn:parent;visible:!desk.current.uid;text:"点击开始书写";onClicked:desk.create()}
            ColumnLayout{
                visible:!!desk.current.uid;anchors.fill:parent;anchors.margins:16;spacing:5
                RowLayout{
                    TextField{id:titleEdit;color:Theme.ink;placeholderTextColor:Theme.hint;background:Item{}
                        Layout.minimumWidth:35;Layout.preferredWidth:100;objectName:"paperTitle";Layout.fillWidth:true;placeholderText:"标题";font.pixelSize:22;font.bold:true;onTextEdited:desk.touch()}
                    GlassButton{text:desk.current.star?"★":"☆";font.pixelSize:19;ToolTip.visible:hovered;ToolTip.text:"置顶";quiet:true;onClicked:desk.change({star:!desk.current.star})}
                    
                    GlassButton{text:"#";quiet:true;ToolTip.visible:hovered;ToolTip.text:"分类与标签";onClicked:desk.meta=!desk.meta}
                    GlassButton{objectName:"finishPaper";accent:true;text:"完成";onClicked:desk.finish()}
                    GlassButton{objectName:"closePaper";text:"×";font.pixelSize:20;Accessible.name:"保存并关闭";ToolTip.visible:hovered;ToolTip.text:"保存并关闭 · Esc";quiet:true;onClicked:desk.finish()}
                }
                RowLayout{
                    visible:desk.meta
                    GlassField{id:folder;Layout.preferredWidth:100;Layout.fillWidth:true;placeholderText:"分类（可选）";onTextEdited:desk.touch()}
                    GlassField{id:tags;Layout.preferredWidth:100;Layout.fillWidth:true;placeholderText:"#标签";onTextEdited:desk.touch()}
                }
                Flow{
                    visible:desk.memo
                    Layout.fillWidth:true;Layout.preferredWidth:240;Layout.preferredHeight:implicitHeight
                    Repeater{
                        model:["标题","正文","粗体","斜体","下划线","划线","列表","编号","清单","表格","附件","撤销","重做"]
                        GlassButton{
                            required property string modelData
                            objectName:"format"+modelData
                            text:({"标题":"H₁","正文":"Aa","列表":"•≡","编号":"1≡","清单":"☑","表格":"▦","附件":"＋","撤销":"↶","重做":"↷","粗体":"B","斜体":"I","下划线":"U","划线":"S"})[modelData]||modelData
                            font.bold:modelData==="粗体";font.italic:modelData==="斜体"
                            font.underline:modelData==="下划线";font.strikeout:modelData==="划线"
                            width:30;height:30;quiet:true;leftPadding:2;rightPadding:2;focusPolicy:Qt.NoFocus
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
                Rectangle{visible:desk.memo;Layout.fillWidth:true;height:1;color:Theme.outline}
                ScrollView{id:paperScroll;Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:80;Layout.preferredHeight:160;Layout.preferredWidth:220;contentWidth:availableWidth;clip:true;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                    TextArea{id:body;width:paperScroll.availableWidth;height:Math.max(paperScroll.availableHeight,contentHeight+24);padding:12;activeFocusOnPress:true;readOnly:false;objectName:"paperBody";wrapMode:TextEdit.Wrap;selectByMouse:true;persistentSelection:true;color:Theme.ink;font.pixelSize:16
                        textFormat:desk.editingMemo?TextEdit.RichText:TextEdit.PlainText
                        placeholderText:desk.memo?"开始书写…":"记下这一刻的想法…"
                        onTextChanged:{desk.touch();images.restart()}
                        onPressed:desk.picked=-1
                        background:Item{}
                        Keys.priority:Keys.BeforeItem
                        Keys.onShortcutOverride:e=>{if(desk.editingMemo && e.key===Qt.Key_V && (e.modifiers & Qt.ControlModifier))e.accepted=true}
                        Keys.onPressed:e=>{
                            if(desk.editingMemo && ((e.key===Qt.Key_V && (e.modifiers & Qt.ControlModifier))||e.matches(StandardKey.Paste)) && desk.db.clipboardPhoto()){
                                e.accepted=true;desk.photo("")
                            }
                        }
                        Repeater{
                            model:desk.photos
                            delegate:Item{
                                id:frame;required property var modelData
                                objectName:"inlineFrame";z:9
                                readonly property rect caret:{let w=body.width,h=body.contentHeight;return body.positionToRectangle(modelData.pos)}
                                x:caret.x;y:caret.y+Math.max(0,caret.height-modelData.h)
                                width:modelData.w;height:modelData.h
                                property real scaled:width
                                Rectangle{
                                    anchors.fill:parent;color:"transparent";border.width:2;border.color:Theme.accent
                                    visible:move.containsMouse||grip.containsMouse||desk.picked===frame.modelData.pos
                                }
                                MouseArea{
                                    id:move;objectName:"movePhoto";anchors.fill:parent;hoverEnabled:true;preventStealing:true
                                    property point from
                                    property int dest:-1
                                    cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                                    onPressed:e=>{desk.picked=frame.modelData.pos;from=Qt.point(e.x,e.y);dest=-1;body.forceActiveFocus()}
                                    onPositionChanged:e=>{
                                        if(!pressed||Math.hypot(e.x-from.x,e.y-from.y)<5)return
                                        let p=mapToItem(body,e.x,e.y)
                                        dest=body.positionAt(p.x,p.y)
                                        marker.x=body.positionToRectangle(dest).x-frame.x
                                        marker.y=body.positionToRectangle(dest).y-frame.y
                                        marker.visible=true
                                    }
                                    onCanceled:marker.visible=false
                                    onReleased:{
                                        marker.visible=false
                                        if(dest>=0)desk.adjust(frame.modelData.pos,dest,0)
                                    }
                                }
                                Rectangle{id:marker;visible:false;width:3;height:25;radius:1;color:Theme.accent}
                                Image{visible:grip.pressed;source:visible?frame.modelData.url:"";width:frame.scaled;height:width*frame.height/frame.width;opacity:.72;sourceSize.width:600}
                                Rectangle{
                                    visible:move.containsMouse||grip.containsMouse||desk.picked===frame.modelData.pos||grip.pressed
                                    width:16;height:16;radius:8;color:Theme.accent;border.color:"white";border.width:2
                                    anchors.bottom:parent.bottom;anchors.right:parent.right
                                    MouseArea{
                                        id:grip;objectName:"sizePhoto";anchors.fill:parent;anchors.margins:-4;hoverEnabled:true;preventStealing:true;cursorShape:Qt.SizeFDiagCursor
                                        property real startX
                                        onPressed:e=>{startX=e.x;frame.scaled=frame.width;desk.picked=frame.modelData.pos}
                                        onPositionChanged:e=>{if(pressed)frame.scaled=Math.max(32,Math.min(body.width-28,frame.width+e.x-startX))}
                                        onReleased:desk.adjust(frame.modelData.pos,frame.modelData.pos,Math.round(frame.scaled))
                                    }
                                }
                                GlassButton{
                                    visible:desk.picked===frame.modelData.pos;anchors.right:parent.right;anchors.top:parent.top
                                    text:"×";width:25;height:25;leftPadding:2;rightPadding:2;ToolTip.visible:hovered;ToolTip.text:"移除图片";onClicked:desk.adjust(frame.modelData.pos,-1,0)
                                }
                            }
                        }
                    }
                }
                ListView{
                    Layout.fillWidth:true;visible:count>0;Layout.preferredHeight:count?72:0;orientation:ListView.Horizontal;clip:true;spacing:6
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