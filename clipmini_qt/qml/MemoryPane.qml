import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout{
    id:pane
    signal post(var row)
    signal annotate(var row)
    property bool photos:true
    property var current:({})
    readonly property var all:{
        if(!visible)return []
        let ranks=new Map(backend.tools.prefs.memory_order.map((k,i)=>[k,i]))
        return backend.memory.entries.slice().sort((a,b)=>(ranks.get(a.uid)??-1)-(ranks.get(b.uid)??-1))
    }
    function arrange(source,target){
        let ids=all.map(v=>v.uid),a=ids.indexOf(source),b=ids.indexOf(target)
        if(a<0||b<0||a===b)return
        ids.splice(b,0,ids.splice(a,1)[0])
        backend.tools.configure({memory_order:ids})
    }
    readonly property var pictures:all.filter(e=>e.picture)
    readonly property var texts:all.filter(e=>!e.picture)
    property var filtered:{
        let q=search.text.trim().toLowerCase()
        return (photos?pictures:texts).filter(e=>!q || (e.text+" "+e.date).toLowerCase().includes(q))
    }
    function inspect(item){current=item;detail.open()}
    function drop(item){current=item;confirm.open()}
    RowLayout{
        GlassButton{text:"图片  "+pane.pictures.length;accent:pane.photos;onClicked:{pane.photos=true;search.clear()}}
        GlassButton{objectName:"memoryTexts";text:"文字  "+pane.texts.length;accent:!pane.photos;onClicked:{pane.photos=false;search.clear()}}
        GlassField{id:search;objectName:"memorySearch";Layout.fillWidth:true;placeholderText:pane.photos?"搜索图片名或日期":"搜索文字或日期"}
    }
    Label{Layout.fillWidth:true;text:"本机独立保存  ·  不参与定期清理  ·  仅手动删除";color:Theme.secondary;font.pixelSize:12;wrapMode:Text.Wrap}
    Item{
        Layout.fillWidth:true;Layout.fillHeight:true
        GridView{
            id:grid;property var orderBoard:HoldOrder{host:grid}
            objectName:"photoGrid";visible:pane.photos
            anchors.fill:parent;clip:true
            cellWidth:width/Math.max(1,Math.floor(width/215));cellHeight:215
            model:visible?pane.filtered:[]
            ScrollBar.vertical:ScrollBar{}
            delegate:ColumnLayout{
                required property var modelData
                id:memoryPhoto;required property int index
                width:grid.cellWidth-12;height:grid.cellHeight-14;spacing:5
                transform:OrderShift{rail:photoRail}
                z:photoRail.moving?10:1
                Item{
                    Layout.fillWidth:true;Layout.fillHeight:true
                    SwipeRail{
                        id:photoRail;anchors.fill:parent;rowIndex:memoryPhoto.index;orderBoard:grid.orderBoard
                        tag:"memoryPhoto";canPin:false;canDelete:false;grid:true
                        tools:["贴图","复制","标注","移除"]
                        onDropped:i=>pane.arrange(memoryPhoto.modelData.uid,grid.model[i].uid)
                        onAction:label=>{
                            let r=memoryPhoto.modelData
                            if(label==="复制")backend.memory.copy(r.uid)
                            else if(label==="移除")pane.drop(r)
                            else if(label==="标注")pane.annotate(r)
                            else pane.post(r)
                        }
                    }
                    MoveGrip{id:photoMove;rail:photoRail;objectName:"photoMove"+memoryPhoto.index;anchors.right:parent.right;anchors.top:parent.top}
                    ActionGrip{rail:photoRail;objectName:"photoActionGrip"+memoryPhoto.index;anchors.right:photoMove.left;anchors.rightMargin:3;anchors.top:parent.top}
                    Image{
                        id:image;anchors.fill:parent;source:modelData.image;sourceSize:Qt.size(600,360)
                        cache:false;asynchronous:true;fillMode:Image.PreserveAspectFit
                    }
                    Label{anchors.centerIn:parent;visible:image.status===Image.Error;text:"副本无法读取";color:Theme.warning}
                    TapHandler{onTapped:if(!photoRail.moving)pane.inspect(modelData)}
                    HoverHandler{cursorShape:Qt.PointingHandCursor}
                }
                Label{text:modelData.date;color:Theme.secondary;font.pixelSize:12}
                RowLayout{
                    Layout.fillWidth:true;spacing:5
                    GlassButton{text:"贴图";tone:GlassButton.Post;Layout.fillWidth:true;padding:6;onClicked:pane.post(modelData)}
                    GlassButton{text:"复制";accent:true;Layout.fillWidth:true;padding:6;onClicked:backend.memory.copy(modelData.uid)}
                    GlassButton{text:"删除";destructive:true;padding:6;onClicked:pane.drop(modelData)}
                }
            }
        }
        ListView{
            id:list;property var orderBoard:HoldOrder{host:list}
            objectName:"memoryTextList";visible:!pane.photos
            anchors.fill:parent;clip:true;model:visible?pane.filtered:[]
            ScrollBar.vertical:ScrollBar{}
            delegate:Item{
                required property var modelData
                id:memoryRow;required property int index
                width:list.width-8;height:Math.max(74,body.implicitHeight+20)
                transform:OrderShift{rail:memoryRail}
                z:memoryRail.moving?10:1
                SwipeRail{
                    id:memoryRail;anchors.fill:parent;rowIndex:memoryRow.index;orderBoard:list.orderBoard
                    caption:memoryRow.modelData.text;tag:"memory";canPin:false;canDelete:false
                    tools:["复制","转待办","转记录","贴桌面","移除"]
                    onDropped:i=>pane.arrange(memoryRow.modelData.uid,list.model[i].uid)
                    onAction:label=>{
                        let r=memoryRow.modelData
                        if(label==="复制")backend.memory.copy(r.uid)
                        else if(label==="移除")pane.drop(r)
                        else if(label==="贴桌面")pane.post(r)
                        else backend.tools.transfer(label==="转记录"?"notes":"tasks",r.text)
                    }
                }
                EntryRule{}
                RowLayout{
                    anchors.fill:parent;anchors.margins:8;opacity:memoryRail.reveal?0:1
                    ColumnLayout{
                        id:body;Layout.fillWidth:true
                        Label{Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;color:Theme.ink;maximumLineCount:3;wrapMode:Text.Wrap;elide:Text.ElideRight;font.pixelSize:15}
                        Label{text:modelData.date+"   ·   "+modelData.text.length+" 字";font.pixelSize:12;color:Theme.secondary}
                        TapHandler{onTapped:if(!memoryRail.moving)pane.inspect(modelData)}
                    }
                    GlassButton{text:"复制";accent:true;onClicked:backend.memory.copy(modelData.uid)}
                    GlassButton{text:"删除";destructive:true;onClicked:pane.drop(modelData)}
                    ActionGrip{rail:memoryRail;objectName:"memoryActionGrip"+memoryRow.index}
                    MoveGrip{rail:memoryRail;objectName:"memoryMove"+memoryRow.index}
                }
            }
        }
        Label{visible:!pane.filtered.length;anchors.centerIn:parent;color:Theme.secondary
            text:search.text?"没有匹配的收藏":"在剪贴板点击「收藏」，即可在这里查看"+(pane.photos?"图片":"文字")}
    }
    GlassDialog{
        id:detail;parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        width:Math.min(670,parent.width-34);height:Math.min(540,parent.height-40)
        title:"记忆窗格  /  "+(pane.current.picture?"图片":"文字")
        ColumnLayout{
            anchors.fill:parent
            Image{visible:!!pane.current.picture;Layout.fillWidth:true;Layout.fillHeight:true
                source:detail.visible?(pane.current.image||""):"";sourceSize:Qt.size(1800,1400);asynchronous:true;cache:false;fillMode:Image.PreserveAspectFit}
            ScrollView{id:entryScroll;visible:!pane.current.picture;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                RecordArea{viewport:entryScroll.contentItem;readOnly:true;text:pane.current.text||"";wrapMode:TextEdit.Wrap;selectByMouse:true;color:Theme.ink;font.pixelSize:16;background:null}}
            RowLayout{
                Label{text:pane.current.date||"";Layout.fillWidth:true;color:Theme.secondary}
                GlassButton{visible:!!pane.current.picture;text:"裁剪与标注";onClicked:{detail.close();pane.annotate(pane.current)}}
                GlassButton{text:"关闭";onClicked:detail.close()}
                GlassButton{text:"复制";accent:true;onClicked:if(backend.memory.copy(pane.current.uid))detail.close()}
            }
        }
    }
    GlassDialog{
        id:confirm;objectName:"memoryDelete";parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        title:"从记忆窗格删除？";width:325
        contentItem:Label{text:"只删除这份收藏副本，剪贴板历史和置顶状态保持不变。";wrapMode:Text.Wrap;color:Theme.secondary}
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(backend.memory.remove(pane.current.uid))pane.current=({})
    }
}
