import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout{
    id:pane
    signal post(var row)
    signal annotate(var row)
    property bool photos:true
    property var current:({})
    readonly property var all:visible?backend.memory.entries:[]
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
            id:grid;objectName:"photoGrid";visible:pane.photos
            anchors.fill:parent;clip:true
            cellWidth:width/Math.max(1,Math.floor(width/215));cellHeight:215
            model:visible?pane.filtered:[]
            ScrollBar.vertical:ScrollBar{}
            delegate:ColumnLayout{
                required property var modelData
                width:grid.cellWidth-12;height:grid.cellHeight-14;spacing:5
                Item{
                    Layout.fillWidth:true;Layout.fillHeight:true
                    Image{
                        id:image;anchors.fill:parent;source:modelData.image;sourceSize:Qt.size(600,360)
                        cache:false;asynchronous:true;fillMode:Image.PreserveAspectFit
                    }
                    Label{anchors.centerIn:parent;visible:image.status===Image.Error;text:"副本无法读取";color:Theme.warning}
                    TapHandler{onTapped:pane.inspect(modelData)}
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
            id:list;objectName:"memoryTextList";visible:!pane.photos
            anchors.fill:parent;clip:true;model:visible?pane.filtered:[]
            ScrollBar.vertical:ScrollBar{}
            delegate:Item{
                required property var modelData
                width:list.width-8;height:Math.max(88,body.implicitHeight+26)
                EntryRule{}
                RowLayout{
                    anchors.fill:parent;anchors.margins:8
                    ColumnLayout{
                        id:body;Layout.fillWidth:true
                        Label{Layout.fillWidth:true;text:modelData.text;textFormat:Text.PlainText;color:Theme.ink;maximumLineCount:3;wrapMode:Text.Wrap;elide:Text.ElideRight;font.pixelSize:15}
                        Label{text:modelData.date+"   ·   "+modelData.text.length+" 字";font.pixelSize:12;color:Theme.secondary}
                        TapHandler{onTapped:pane.inspect(modelData)}
                    }
                    GlassButton{text:"复制";accent:true;onClicked:backend.memory.copy(modelData.uid)}
                    GlassButton{text:"删除";destructive:true;onClicked:pane.drop(modelData)}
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
