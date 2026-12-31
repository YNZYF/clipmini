import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
ColumnLayout {
    id:desk
    readonly property var localColors:Theme.forWindow(Window.window)
    function placement(){
        if(!save())return null
        return {title:memo?"备忘录":"灵机一动",scope:(memo?"memos":"ideas")+(scope.currentIndex===3?":trash":""),rows:wall.model.map(r=>({
            uid:r.uid,title:r.title||r.body||(r.links.length?r.links[0].name:"未命名"),kind:r.group||r.kind,
            image:r.links.length&&r.links[0].image?r.links[0].url:""
        }))}
    }
    function openPlaced(uid){
        let row=db.row(uid)
        if(row.uid)inspect(row)
    }
    required property var host
    readonly property var db:backend.notebook
    // One QVariant snapshot per visible desk. The hidden detail rail no
    // longer instantiates a duplicate list of the wall's entire model.
    readonly property var catalogRows:visible?db.catalog:[]
    readonly property var filteredRows:{
        if(!visible)return []
        const needle=search.text.toLowerCase().trim(), group=groups.currentText
        const kind=scope.currentText, mode=scope.currentIndex, groupOn=groups.currentIndex>0
        const hits=needle?new Set(db.matchingIds(needle,collecting&&memo)):null
        return catalogRows.filter(r=>{
            if(r.book!==(memo&&!collecting)||r.trash!==(mode===3)||(mode===1&&!r.star)||(groupOn&&r.group!==group))return false
            if(collecting&&memo){
                if(mode===2&&!r.links.length)return false
                return !hits||hits.has(r.uid)
            }
            if(mode===2&&!(r.links.length||r.hasPictures))return false
            if(mode>=4&&r.kind!==kind)return false
            return !hits||hits.has(r.uid)
        })
    }
    property bool small:false
    readonly property bool interacting:body.inputMethodComposing||formatShelf.opened||swatches.visible||picker.visible||!!dragRow
    readonly property bool memo:small || host.section==="备忘录"
    property bool flowing:false
    property var floats:[]
    property var fitted:[]
    property real bottomEdge:0
    property bool liveMove:false
    Timer{id:reflow;interval:32;onTriggered:desk.fit()}
    function fit(){
        if(!editingMemo||!current.uid||!visible||body.width<110||body.inputMethodComposing)return
        let span=Math.floor(body.width-24),bottom=0
        let a=floats.map((f,i)=>{
            let w=Math.min(span,f.w),h=f.h*w/f.w
            let x=Math.max(0,Math.min(span-w,f.x))
            bottom=Math.max(bottom,f.y+h+34)
            return Object.assign({},f,{x:x,w:w,h:h,pos:-2-i,free:true})
        })
        flowing=true
        try{if(a.length||fitted.length)db.flow(body.textDocument,a,span)}finally{flowing=false}
        bottomEdge=bottom;fitted=a
        updateImages()
    }
    function place(f,x,y,w,wrap){
        let a=floats.slice(), i=f.free?-2-f.pos:a.length
        if(!f.free && db.adjustPhoto(body.textDocument,f.pos,-1,0)<0)return
        a[i]={url:f.url,x:Math.round(Math.max(0,Math.min(body.width-w-24,x-12))),y:Math.round(Math.max(0,y-12)),w:w,h:Math.round(f.h*w/f.w),wrap:wrap}
        floats=a;picked=-2-i
        if(liveMove){if(!reflow.running)reflow.start()}
        else{touch();fit()}
    }
    Timer{id:layoutDelay;interval:70;onTriggered:desk.fit()}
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
    property string pendingSearch:""
    function openSearch(uid){pendingSearch=uid;reloadDesk.restart()}
    property var photos:[]
    property int picked:-1
    property int density:0
    readonly property var tints:["#ffedc4","#d4f2e5","#dfeaff","#ffdfd5","#ede3fb","#e4efce","#fbe0ea"]
    readonly property var inks:["#95601b","#246954","#405d99","#974738","#68528b","#526e31","#924568"]
    function hue(r,i){return r.hue>=0&&r.hue<7?r.hue:i%7}
    function paint(h){
        let c=Qt.darker(inks[h],1)
        return Theme.dark?Qt.tint(desk.localColors.sheet,Qt.rgba(c.r,c.g,c.b,.4)):tints[h]
    }
    function recolor(row,h){
        if(!db.patch(row.uid,{hue:h}))status="改色未保存"
    }
    Popup{
        id:swatches;property var row:({})
        parent:Overlay.overlay;anchors.centerIn:parent;modal:true;padding:12
        background:SheetSurface{radius:18}
        Row{
            spacing:4
            Repeater{model:7
                delegate:Button{
                    required property int index
                    objectName:"hue"+index;width:31;height:31
                    Accessible.name:["蜜杏","薄荷","晴蓝","珊瑚","丁香","青梨","蔷薇"][index]
                    ToolTip.visible:hovered;ToolTip.text:Accessible.name
                    background:Rectangle{radius:16;color:desk.tints[parent.index];border.color:desk.inks[parent.index];border.width:parent.hovered||swatches.row.hue===parent.index?2:0}
                    onClicked:{swatches.close();desk.recolor(swatches.row,index)}
                }
            }
            GlassButton{quiet:true;text:"自动";onClicked:{swatches.close();desk.recolor(swatches.row,-1)}}
        }
    }
    function updateImages(){
        if(liveMove)return
        photos=editingMemo && current.uid?db.pictures(body.textDocument).concat(fitted):[]
    }
    Timer{id:images;interval:30;onTriggered:desk.updateImages()}
    function photo(url){
        let p=db.insertPhoto(body.textDocument,body.selectionStart,body.selectionEnd,Math.floor(body.width-32),url)
        if(p<0){db.notice("图片不可用或尺寸过大");return false}
        body.cursorPosition=p;touch();images.restart();return true
    }
    function include(row,pos){
        row=db.row(row.uid);if(!row.uid)return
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
        id:ghost;visible:!!desk.dragRow;z:500;width:145;height:38;radius:12;color:desk.localColors.selected
        Label{anchors.centerIn:parent;color:"white";text:desk.memo?"松开插入正文":"拖至左侧「备忘录」"}
    }
    function trash(row){
        if(!save())return
        if(db.patch(row.uid,{trash:!row.trash})){
            if(current.uid===row.uid)choose({})
            db.notice(row.trash?"已恢复":"已移到最近删除")
        }
    }
    function adjust(pos,target,w){
        if(pos<=-2){
            let a=floats.slice(),i=-pos-2,f=a[i]
            if(!f)return
            if(target<0&&w===0){a.splice(i,1);floats=a;picked=-1;touch();fit()}
            else place(Object.assign({},f,{free:true,pos:pos}),12+f.x,12+f.y,w,f.wrap)
            return
        }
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
        collecting=false;expanded=false
        choose({})
        detail=false
        search.forceActiveFocus()
    }
    Shortcut{sequence:"Escape";enabled:desk.visible && !!desk.current.uid && (desk.detail||desk.memo) && !picker.visible && !formatShelf.opened;onActivated:desk.finish()}
    function beginEdit(){
        body.forceActiveFocus()
        body.cursorPosition=body.length
    }
    function save(){
        if(liveMove)return false
        if(!dirty)return true
        let data=Object.assign({},current,{title:titleEdit.text,body:plainText(),rich:editingMemo?db.cleanHtml(body.textDocument):"",floats:floats,group:folder.text.trim(),tags:tags.text.trim()})
        let key=db.put(data)
        if(!key){status="未保存，请检查磁盘";return false}
        current=db.row(key)
        dirty=false;status="已保存到本机"
        return true
    }
    function choose(row){
        if(!save())return
        if(row.uid&&row.rich===undefined)row=db.row(row.uid)
        loading=true
        picked=-1;meta=false;photos=[];fitted=[];bottomEdge=0;floats=row.floats||[]
        current=row
        titleEdit.text=row.title||"";editingMemo=!!row.book;body.text=editingMemo?(row.rich||db.legacy(row.body||"")):(row.body||"");folder.text=row.group||"";tags.text=row.tags||""
        body.cursorPosition=0
        status="";loading=false;images.restart();layoutDelay.restart()
    }
    function touch(){if(!loading && !flowing && current.uid){dirty=true;delay.restart()}}
    function change(fields){
        if(!save())return
        current=Object.assign({},current,fields);touch();save()
    }
    function create(){
        if(!save())return
        search.clear();scope.currentIndex=0;groups.currentIndex=0
        let key=db.put({book:memo,kind:memo?"笔记":"文字"})
        if(key){collecting=false;detail=true;choose(db.row(key));Qt.callLater(beginEdit)}
    }
    function refresh(){
        if(!visible || !save())return
        collecting=false;expanded=false;detail=false;search.clear();scope.currentIndex=0;groups.currentIndex=0
        if(pendingSearch){
            let key=pendingSearch;pendingSearch="";let row=db.row(key)
            if(row.uid&&!row.trash&&row.book===memo)inspect(row)
        }else if(memo&&pending){
            let row=pending;pending=null;create();include(row,0)
        }else if(current.uid)choose({})
    }
    Timer{id:reloadDesk;interval:0;onTriggered:desk.refresh()}
    function releaseSavedView(){
        if(visible||picker.visible||!save())return
        reloadDesk.stop();delay.stop();if(current.uid)choose({})
        images.stop();layoutDelay.stop();reflow.stop();swatches.close();detail=false;dragRow=null
    }
    onVisibleChanged:if(visible)reloadDesk.restart();else releaseSavedView()
    onMemoChanged:reloadDesk.restart()
    Component.onCompleted:reloadDesk.restart()


    Timer{id:delay;interval:450;onTriggered:desk.save()}
    Connections{target:Qt.application;function onAboutToQuit(){desk.save()}}
    Connections{target:desk.Window.window;function onActiveChanged(){
        if(!desk.visible)return
        if(!desk.Window.window?.active)desk.save()
        else if(desk.current.uid&&!desk.dirty){
            let latest=desk.db.row(desk.current.uid)
            if(latest.uid&&latest.stamp!==desk.current.stamp)desk.choose(latest)
        }
    }}
    Connections{
        target:desk.db
        function onNotice(value){
            if(desk.small)return
            tipText.text=value;tip.show();dismiss.restart()
            if(desk.visible&&!desk.memo&&!desk.current.uid)desk.refresh()
        }
    }
    Window{
        id:tip;flags:Qt.ToolTip|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus|Qt.WindowStaysOnTopHint
        width:288;height:46;color:"transparent";x:(Screen.width-width)/2;y:64
        Rectangle{anchors.fill:parent;radius:18;color:desk.localColors.sheet;border.color:desk.localColors.stroke
            Label{id:tipText;anchors.centerIn:parent;color:desk.localColors.ink}}
        Timer{id:dismiss;interval:1800;onTriggered:tip.hide()}
    }
    RowLayout{
        visible:!desk.small||!desk.detail
        GlassButton{visible:desk.memo&&desk.detail;text:"‹ 返回";onClicked:desk.finish()}
        GlassButton{visible:desk.memo&&!desk.detail;objectName:"homeNotes";text:"笔记";accent:!desk.collecting;onClicked:{desk.collecting=false;scope.currentIndex=0;groups.currentIndex=0}}
        GlassButton{visible:desk.memo&&!desk.detail;objectName:"homeSparks";text:"灵感";accent:desk.collecting;onClicked:{desk.collecting=true;scope.currentIndex=0;groups.currentIndex=0}}
        GlassField{id:search;Layout.minimumWidth:20;Layout.preferredWidth:85;Layout.fillWidth:true;placeholderText:desk.small?"搜索":"搜索标题、正文、标签或附件"}

        GlassChoice{id:scope;visible:!desk.small;model:desk.memo?["全部","置顶","有附件","最近删除"]:["全部","置顶","有附件","最近删除","文字","图片","文件","链接"]}
        GlassButton{visible:desk.memo&&desk.detail;text:desk.expanded?"显示列表":"专注";quiet:true;onClicked:desk.expanded=!desk.expanded}
        ActionShelf{visible:!desk.memo;label:"灵感工具"
        GlassButton{visible:!desk.detail&&!desk.small;text:desk.density?"紧凑":"舒展";quiet:true;onClicked:desk.density=1-desk.density}
        GlassButton{visible:!desk.memo;text:"常用语";quiet:true;onClicked:if(desk.save())desk.host.section="常用语"}
        GlassButton{text:"收集剪贴板";onClicked:if(!desk.db.collect())desk.status="没有可收集的内容"}
        }
        GlassButton{visible:desk.memo&&!desk.detail&&!desk.small;text:desk.density?"紧凑":"舒展";quiet:true;onClicked:desk.density=1-desk.density}
        GlassButton{objectName:"newPaper";accent:true;text:desk.small?"＋ 新建":desk.memo?"＋ 新建备忘录":"＋ 记灵感";onClicked:desk.create()}
    }
    RowLayout{
        visible:!desk.memo||(!desk.detail&&!desk.small&&(groups.model.length>1||desk.collecting))
        GlassButton{visible:desk.detail;text:"‹ 全部卡片";onClicked:desk.finish()}
        GlassButton{visible:desk.detail;text:"添加附件";onClicked:picker.open()}
        GlassChoice{visible:!desk.detail&&groups.model.length>1;model:groups.model;currentIndex:groups.currentIndex;onActivated:i=>groups.currentIndex=i}
        Label{Layout.fillWidth:true;text:desk.memo?(desk.collecting?"点按卡片，新建一篇备忘录":"按分类查看笔记"):"选中内容按 "+backend.services.sparkHotkey+" 自动收集";elide:Text.ElideRight;color:desk.localColors.secondary;font.pixelSize:12}

    }
    Item{
        id:stage
        Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0;Layout.preferredWidth:420
        GridView{
            anchors.fill:parent
            id:wall;property var orderBoard:HoldOrder{host:wall}
            objectName:"sparkWall";visible:!desk.detail
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            model:{
                if(!visible)return []
                let order=backend.tools.cardOrder
                if(!order.length)return desk.filteredRows
                let ranks=new Map(order.map((k,i)=>[k,i]))
                return desk.filteredRows.slice().sort((a,b)=>Number(b.star)-Number(a.star)||(ranks.get(a.uid)??-1)-(ranks.get(b.uid)??-1))
            }
            cellWidth:Math.max(1,(width-8)/Math.max(1,Math.floor((width-8)/(desk.small?142:desk.density?216:170))))
            cellHeight:desk.small?112:desk.density?174:138
            // Keep a modest prefetch band; avoid instantiating several
            // screens of card actions before the first grid is usable.
            cacheBuffer:Math.round(cellHeight*.30)
            reuseItems:true
            ScrollBar.vertical:ScrollBar{}
            Label{anchors.centerIn:parent;visible:!wall.count;text:desk.memo&&!desk.collecting?"暂无笔记 · 点「新建」开始书写":"暂无卡片 · 选中内容按 "+backend.services.sparkHotkey;color:desk.localColors.secondary}
            delegate:Item{
                id:tileCard;required property int index;required property var modelData
                GridView.onPooled:{single.stop();cardRail.cancelSort();cardRail.close();hit.moved=false}
                GridView.onReused:{single.stop();cardRail.close();hit.moved=false}
                width:wall.cellWidth;height:wall.cellHeight
                z:cardRail.moving?15:1
                transform:OrderShift{rail:cardRail}
                readonly property var first:modelData.links.length?modelData.links[0]:null
                readonly property bool photo:!!first && !!first.image
                readonly property bool file:!!first && first.url.startsWith("file:")
                readonly property int hue:desk.hue(modelData,index)
                readonly property color tone:["#96621f","#23685e","#425e99","#99534c","#6b5389","#597436","#8f4869"][hue]
                Rectangle{
                    anchors.fill:parent;anchors.margins:5;radius:14
                    color:desk.paint(tileCard.hue)
                    border.color:cardRail.moving||hit.containsMouse?tileCard.tone:"transparent"
                    ColumnLayout{
                        anchors.fill:parent;anchors.margins:11;spacing:4
                        RowLayout{
                            Rectangle{width:6;height:6;radius:3;color:Theme.dark?desk.localColors.ink:tileCard.tone}
                            Label{text:(!desk.small&&tileCard.modelData.star?"★ ":"")+(desk.small?"":tileCard.photo?"图片":tileCard.modelData.kind)+(tileCard.modelData.links.length>1?" · "+tileCard.modelData.links.length:"");color:Theme.dark?desk.localColors.ink:tileCard.tone;font.pixelSize:11;font.bold:true}
                            Item{Layout.fillWidth:true}
                        }
                        RowLayout{
                            Layout.fillWidth:true;Layout.fillHeight:true;spacing:7
                            Image{
                                id:thumb;objectName:"sparkThumbnail";visible:tileCard.file && status!==Image.Error
                                Layout.preferredWidth:tileCard.photo?1:36;Layout.preferredHeight:tileCard.photo?1:36
                                Layout.fillWidth:tileCard.photo;Layout.fillHeight:tileCard.photo
                                source:tileCard.photo?tileCard.first.url:tileCard.file?desk.db.iconFor(tileCard.first.url):""
                                fillMode:Image.PreserveAspectFit;sourceSize.width:360;sourceSize.height:240;asynchronous:true;autoTransform:true;cache:!tileCard.photo
                            }
                            ColumnLayout{
                                visible:!tileCard.photo||thumb.status===Image.Error
                                Layout.fillWidth:true;Layout.fillHeight:true;spacing:3
                                Label{
                                    Layout.fillWidth:true;textFormat:Text.PlainText;color:desk.localColors.ink
                                    text:tileCard.modelData.title||tileCard.modelData.body||(tileCard.modelData.book?(tileCard.modelData.hasPictures?"图片笔记":"未命名笔记"):"空白灵感")
                                    wrapMode:Text.Wrap;maximumLineCount:tileCard.modelData.title&&summary.visible?1:3;elide:Text.ElideRight
                                    font.pixelSize:14;font.weight:Font.DemiBold
                                }
                                Label{
                                    id:summary;visible:!!tileCard.modelData.title && !!text && text!==tileCard.modelData.title
                                    Layout.fillWidth:true;text:tileCard.modelData.body;textFormat:Text.PlainText
                                    color:desk.localColors.secondary;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight;font.pixelSize:12
                                }
                                Item{Layout.fillHeight:true}
                            }
                        }
                        Label{Layout.fillWidth:true;color:Theme.dark?desk.localColors.secondary:tileCard.tone;font.pixelSize:11;textFormat:Text.PlainText;elide:Text.ElideRight;text:Qt.formatDateTime(new Date(tileCard.modelData.stamp),"MM/dd  hh:mm")+"   "+(tileCard.modelData.group||tileCard.modelData.tags||"")}
                    }
                    SwipeRail{
                        id:cardRail;objectName:"paperRail"+tileCard.index;rowIndex:tileCard.index;orderBoard:wall.orderBoard;tag:"paper";grid:true
                        width:parent.width;height:Math.min(parent.height,39);anchors.bottom:parent.bottom
                        tools:["编辑","改色"].concat(tileCard.modelData.body?["复制","转待办","转记录","贴桌面"]:["复制","转记录"])
                        onAction:label=>{
                            let r=desk.db.row(tileCard.modelData.uid);if(!r.uid)return
                            let v=[r.title,r.body].filter(Boolean).join("\n")||(tileCard.first?tileCard.first.url:"")
                            if(label==="编辑")desk.inspect(r)
                            else if(label==="改色"){swatches.row=r;swatches.open()}
                            else if(label==="复制")backend.copyPlain(v)
                            else if(label==="贴桌面"){let a=backend.tools.clipArea();backend.desktopPins.pinClip(v,"",a.cx,a.cy)}
                            else backend.tools.transfer(label==="转待办"?"tasks":"notes",v)
                        }
                        surface:parent
                        bodySwipe:!desk.collecting
                        pinned:!!tileCard.modelData.star
                        restore:!!tileCard.modelData.trash
                        onPin:{
                            let row=tileCard.modelData
                            if(desk.save())desk.db.patch(row.uid,{star:!row.star})
                        }
                        onRemove:desk.trash(tileCard.modelData)
                        onDropped:i=>{
                            if(i<0||i===tileCard.index)return
                            let keys=wall.model.map(r=>r.uid)
                            keys.splice(i,0,keys.splice(tileCard.index,1)[0])
                            let row=tileCard.modelData,star=!!wall.model[i].star
                            if(star!==!!row.star&&!desk.db.patch(row.uid,{star:star}))return
                            backend.tools.sortCards(keys)
                        }
                    }
                    MouseArea{
                        id:hit;objectName:"sparkHit";anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;preventStealing:desk.collecting
                        property point origin
                        property bool moved:false
                        onPressed:e=>{origin=Qt.point(e.x,e.y);moved=false}
                        onPositionChanged:e=>{if(!desk.memo&&pressed&&!cardRail.moving&&!cardRail.swiping && (moved||Math.hypot(e.x-origin.x,e.y-origin.y)>7)){moved=true;single.stop();desk.track(hit,e,tileCard.modelData)}}
                        onReleased:e=>{if(moved)desk.release(hit,e)}
                        onClicked:if(!moved&&!cardRail.moving){if(desk.memo&&desk.collecting)desk.include(tileCard.modelData,0);else if(tileCard.first)single.restart();else desk.inspect(tileCard.modelData)}
                        onCanceled:desk.dragRow=null
                        onDoubleClicked:{single.stop();if(tileCard.first&&!desk.db.reveal(tileCard.first.url))desk.db.notice("无法打开，请检查原文件路径")}
                        Timer{id:single;interval:Qt.styleHints.mouseDoubleClickInterval;onTriggered:desk.inspect(tileCard.modelData)}
                    }
                    Row{
                        anchors.top:parent.top;anchors.right:parent.right;anchors.margins:4
                        MoveGrip{rail:cardRail;permitted:!desk.collecting;bookmarkNumber:desk.localColors===Theme.miniColors?tileCard.index+1:0;objectName:"paperActionGrip"+tileCard.index;width:24;height:26}
                        GlassButton{objectName:"editSpark";text:desk.collecting?"插入":"编辑";font.pixelSize:11;height:26;quiet:true;leftPadding:hasBadge?26:5;rightPadding:5;onClicked:desk.collecting?desk.include(tileCard.modelData,0):desk.inspect(tileCard.modelData)}
                    }
                }
            }
        }
        ColumnLayout{
            id:rail;visible:desk.memo&&desk.detail&&!desk.expanded&&!desk.small
            width:Math.min(210,stage.width*.29);height:stage.height
            RowLayout{
                Layout.fillWidth:true
                GlassButton{text:"笔记";Layout.fillWidth:true;accent:!desk.collecting;quiet:desk.collecting;onClicked:desk.collecting=false}
                GlassButton{objectName:"showSparks";text:"灵感";Layout.fillWidth:true;accent:desk.collecting;quiet:!desk.collecting;onClicked:desk.collecting=true}
            }
            Label{visible:desk.collecting;text:"拖入正文或点按插入";font.pixelSize:11;color:desk.localColors.secondary}
            GlassChoice{id:groups;visible:model.length>1;Layout.fillWidth:true
                model:["分类筛选 · 全部"].concat([...new Set(desk.catalogRows.filter(r=>r.book===(desk.memo&&!desk.collecting)&&r.group).map(r=>r.group))].sort())}
            ListView{
                id:list;Layout.fillWidth:true;Layout.fillHeight:true;spacing:5;clip:true
                model:visible?desk.filteredRows:[]
                ScrollBar.vertical:ScrollBar{}
                Label{anchors.centerIn:parent;visible:!list.count;text:"暂无内容";color:desk.localColors.secondary}
                delegate:Rectangle{
                    id:tile;required property int index;required property var modelData;width:list.width;height:74;radius:10
                    color:desk.paint(desk.hue(modelData,index))
                    border.color:desk.current.uid===modelData.uid?desk.localColors.accent:"transparent"
                    ColumnLayout{anchors.fill:parent;anchors.margins:11;spacing:3
                        Label{Layout.fillWidth:true;color:desk.localColors.ink;font.bold:true;textFormat:Text.PlainText;elide:Text.ElideRight;text:(tile.modelData.star?"★  ":"")+(tile.modelData.title||tile.modelData.body.split("\n")[0]||"未命名")}
                        Label{Layout.fillWidth:true;color:desk.localColors.secondary;textFormat:Text.PlainText;elide:Text.ElideRight;text:(tile.modelData.title?tile.modelData.body:tile.modelData.body.split("\n").slice(1).join(" ")).trim()||tile.modelData.tags||(tile.modelData.links.length?"附件 · "+tile.modelData.links.length:"")}
                        Label{Layout.fillWidth:true;color:desk.localColors.accent;font.pixelSize:11;elide:Text.ElideRight;textFormat:Text.PlainText;text:Qt.formatDateTime(new Date(tile.modelData.stamp),"MM/dd hh:mm")+"   "+(tile.modelData.group||tile.modelData.kind)}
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
            id:sheet;visible:desk.detail;x:rail.visible?rail.width+10:0;width:stage.width-x;height:stage.height;color:Theme.dark?desk.localColors.sheet:"#fdfefd";radius:16

            ColumnLayout{
                visible:!!desk.current.uid;anchors.fill:parent;anchors.margins:desk.small?5:16;spacing:desk.small?1:5
                RowLayout{
                    TextField{id:titleEdit;color:desk.localColors.ink;placeholderTextColor:desk.localColors.hint;background:Item{}
                        Layout.minimumWidth:35;Layout.preferredWidth:100;objectName:"paperTitle";Layout.fillWidth:true;placeholderText:"标题";font.pixelSize:desk.small?16:22;font.bold:true;onTextEdited:desk.touch()}
                    ActionShelf{visible:desk.memo;id:formatShelf;objectName:"formatTools";label:"文字格式与附件";columns:4;cell:56
                    Repeater{
                        model:["标题","正文","粗体","斜体","下划线","划线","列表","编号","清单","表格","附件","撤销","重做"]
                        GlassButton{
                            required property string modelData
                            objectName:"format"+modelData
                            text:modelData
                            font.bold:modelData==="粗体";font.italic:modelData==="斜体"
                            font.underline:modelData==="下划线";font.strikeout:modelData==="划线"
                            implicitHeight:31;quiet:false;leftPadding:2;rightPadding:2;focusPolicy:Qt.NoFocus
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
                    
                    GlassButton{text:"#";quiet:true;ToolTip.visible:hovered;ToolTip.text:"分类与标签";onClicked:desk.meta=!desk.meta}
                    GlassButton{objectName:"finishPaper";accent:true;text:"完成";onClicked:desk.finish()}
                    GlassButton{objectName:"closePaper";text:"×";font.pixelSize:20;Accessible.name:"保存并关闭";ToolTip.visible:hovered;ToolTip.text:"保存并关闭 · Esc";quiet:true;onClicked:desk.finish()}
                }
                RowLayout{
                    visible:desk.meta
                    GlassField{id:folder;Layout.preferredWidth:100;Layout.fillWidth:true;placeholderText:"分类（可选）";onTextEdited:desk.touch()}
                    GlassField{id:tags;Layout.preferredWidth:100;Layout.fillWidth:true;placeholderText:"#标签";onTextEdited:desk.touch()}
                }
                Rectangle{visible:desk.memo;Layout.fillWidth:true;height:1;color:desk.localColors.outline}
                ScrollView{id:paperScroll;Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:desk.small?30:80;Layout.preferredHeight:160;Layout.preferredWidth:220;contentWidth:availableWidth;clip:true;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                    TextArea{id:body;width:paperScroll.availableWidth;height:Math.max(paperScroll.availableHeight,contentHeight+24,desk.bottomEdge);padding:12;onWidthChanged:layoutDelay.restart();onInputMethodComposingChanged:if(!inputMethodComposing)layoutDelay.restart();activeFocusOnPress:true;readOnly:false;objectName:"paperBody";wrapMode:TextEdit.Wrap;selectByMouse:true;persistentSelection:true;color:desk.localColors.ink;font.pixelSize:16
                        textFormat:desk.editingMemo?TextEdit.RichText:TextEdit.PlainText
                        placeholderText:desk.memo?"开始书写…":"记下这一刻的想法…"
                        onTextChanged:if(!desk.flowing){desk.touch();images.restart();if(desk.floats.length)layoutDelay.restart()}
                        onPressed:desk.picked=-1
                        background:Item{}
                        Keys.priority:Keys.BeforeItem
                        Keys.onShortcutOverride:e=>{if(desk.editingMemo && [Qt.Key_V,Qt.Key_C,Qt.Key_X].includes(e.key) && (e.modifiers & Qt.ControlModifier))e.accepted=true}
                        Keys.onPressed:e=>{
                            if(desk.editingMemo && desk.floats.length && (e.matches(StandardKey.Copy)||e.matches(StandardKey.Cut))){
                                let a=body.selectionStart,b=body.selectionEnd
                                if(desk.db.copyRange(body.textDocument,a,b)){
                                    e.accepted=true
                                    if(e.matches(StandardKey.Cut))body.remove(a,b)
                                }
                                return
                            }
                            if(desk.editingMemo && ((e.key===Qt.Key_V && (e.modifiers & Qt.ControlModifier))||e.matches(StandardKey.Paste)) && desk.db.clipboardPhoto()){
                                e.accepted=true;desk.photo("")
                            }
                        }
                        Repeater{
                            model:desk.photos
                            delegate:Item{
                                id:frame;required property var modelData
                                objectName:"inlineFrame";z:marker.visible?100:9
                                readonly property rect caret:{let w=body.width,h=body.contentHeight;return marker.visible?Qt.rect(move.initial.x,move.initial.y,0,0):modelData.free?Qt.rect(modelData.x+12,modelData.y+12,0,0):body.positionToRectangle(modelData.pos)}
                                x:caret.x;y:caret.y+Math.max(0,caret.height-modelData.h)

                                width:modelData.w;height:modelData.h
                                property real scaled:width
                                Image{anchors.fill:parent;visible:!!frame.modelData.free&&!marker.visible;source:visible?frame.modelData.url:"";smooth:true;mipmap:true;sourceSize.width:Math.min(1600,width*2)}
                                Rectangle{
                                    anchors.fill:parent;color:"transparent";border.width:2;border.color:desk.localColors.accent
                                    visible:!marker.visible&&(move.containsMouse||grip.containsMouse||desk.picked===frame.modelData.pos)
                                }
                                MouseArea{
                                    id:move;objectName:"movePhoto";anchors.fill:parent;hoverEnabled:true;preventStealing:true
                                    property point from
                                    property var sourcePhoto
                                    property point initial
                                    function endMove(cancel){
                                        if(!marker.visible)return
                                        reflow.stop()
                                        if(cancel)desk.place(sourcePhoto,initial.x,initial.y,frame.width,sourcePhoto.wrap!==false)
                                        marker.visible=false;desk.liveMove=false
                                        desk.touch();desk.fit()
                                    }
                                    cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                                    onPressed:e=>{desk.picked=frame.modelData.pos;from=Qt.point(e.x,e.y);initial=Qt.point(frame.x,frame.y);sourcePhoto=frame.modelData;body.forceActiveFocus()}
                                    onPositionChanged:e=>{
                                        if(!pressed)return
                                        let p=mapToItem(body,e.x,e.y)
                                        if(Math.hypot(e.x-from.x,e.y-from.y)<4&&!marker.visible)return
                                        let x=Math.max(12,Math.min(body.width-frame.width-12,p.x-from.x)),y=Math.max(12,p.y-from.y)
                                        desk.liveMove=true
                                        marker.visible=true
                                        desk.place(sourcePhoto,x,y,frame.width,sourcePhoto.wrap!==false)
                                        sourcePhoto=Object.assign({},sourcePhoto,{free:true,pos:desk.picked})
                                        marker.x=x-frame.x;marker.y=y-frame.y
                                    }
                                    onCanceled:endMove(true)
                                    onReleased:endMove(false)
                                }
                                Image{id:marker;visible:false;width:frame.width;height:frame.height;opacity:.95;source:frame.modelData.url;sourceSize.width:Math.min(1600,width*2);smooth:true}
                                GlassButton{
                                    objectName:"wrapPhoto";visible:desk.picked===frame.modelData.pos
                                    anchors.left:parent.left;anchors.top:parent.top;height:24;padding:4;font.pixelSize:11
                                    text:frame.modelData.free&&frame.modelData.wrap?"环绕":"叠放"
                                    ToolTip.visible:hovered;ToolTip.text:"切换文字环绕与自由叠放"
                                    onClicked:desk.place(frame.modelData,frame.x,frame.y,frame.width,!frame.modelData.free||!frame.modelData.wrap)
                                }













                                Image{visible:grip.pressed;source:visible?frame.modelData.url:"";width:frame.scaled;height:width*frame.height/frame.width;opacity:.72;sourceSize.width:600}
                                Rectangle{
                                    visible:move.containsMouse||grip.containsMouse||desk.picked===frame.modelData.pos||grip.pressed
                                    width:16;height:16;radius:8;color:desk.localColors.accent;border.color:"white";border.width:2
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
                    Layout.fillWidth:true;visible:count>0&&!desk.small;Layout.preferredHeight:count?72:0;orientation:ListView.Horizontal;clip:true;spacing:6
                    model:desk.current.links||[]
                    delegate:Rectangle{
                        id:att;required property int index;required property var modelData;width:160;height:68;radius:9;color:desk.localColors.field
                        RowLayout{anchors.fill:parent;anchors.margins:5
                            Image{source:att.modelData.image?att.modelData.url:desk.db.iconFor(att.modelData.url);visible:!!source.toString();sourceSize.width:96;Layout.preferredWidth:44;Layout.preferredHeight:48;fillMode:Image.PreserveAspectFit;asynchronous:true}
                            Label{Layout.rightMargin:25;text:att.modelData.name;textFormat:Text.PlainText;Layout.fillWidth:true;elide:Text.ElideMiddle;color:desk.localColors.accent}
                        }
                        MouseArea{anchors.fill:parent;onDoubleClicked:if(!desk.db.reveal(att.modelData.url))desk.status="无法打开原路径"}
                        GlassButton{anchors.right:parent.right;anchors.top:parent.top;text:"×";quiet:true;width:28;leftPadding:2;rightPadding:2;ToolTip.visible:hovered;ToolTip.text:"移除附件，保留原文件";onClicked:{let a=desk.current.links.slice();a.splice(att.index,1);desk.change({links:a})}}
                    }
                }
                RowLayout{visible:!desk.small
                    Label{Layout.fillWidth:true;elide:Text.ElideRight;text:desk.dirty?"保存中…":desk.status||"仅保存在本机";color:desk.localColors.secondary;font.pixelSize:11}
                    ActionShelf{label:"笔记操作"
                    GlassButton{quiet:true;text:"复制";onClicked:backend.copyClip(desk.plainText()||desk.current.links.map(r=>r.url).join("\n"))}
                    GlassButton{quiet:true;text:desk.memo?"加入今日记录":"转为备忘录";onClicked:{
                        if(!desk.save())return
                        if(desk.memo)backend.tools.transfer("notes",[titleEdit.text,desk.plainText()].join("\n"))
                        else{desk.change({book:true});if(!desk.dirty)desk.host.section="备忘录"}
                    }}
                    }
                }
            }
            DropArea{anchors.fill:parent;enabled:!!desk.current.uid;onDropped:e=>{
                let links=desk.db.files(e.urls)
                if(links.length && (e.supportedActions & Qt.CopyAction)){desk.change({links:desk.current.links.concat(links)});e.accept(Qt.CopyAction)}
            }}
        }
    }
    FileDialog{id:picker;fileMode:FileDialog.OpenFiles;onAccepted:{desk.change({links:desk.current.links.concat(desk.db.files(selectedFiles))});Qt.callLater(desk.releaseSavedView)}
        onRejected:Qt.callLater(desk.releaseSavedView)}
}