import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Item {
    id:zone
    required property var dataRow
    property int targetIndex:-1
    property int moving:-1
    property int chosen:-1
    property string notice:""
    function openItem(i){
        if(!backend.desktopPins.openLink(dataRow.id,i))notice="无法打开，请检查路径或默认应用"
        else notice=""
    }
    DropArea{
        id:drop;anchors.fill:parent
        onEntered:e=>{e.accepted=e.hasUrls && !!(e.supportedActions & Qt.CopyAction)}
        onDropped:e=>{
            if(backend.desktopPins.addLinks(zone.dataRow.id,e.urls)){e.accept(Qt.CopyAction);zone.notice=""}
            else zone.notice="重复、非本机路径或已满 100 项"
        }
    }
    Rectangle{anchors.fill:parent;radius:12;visible:drop.containsDrag;color:Theme.hoverTint;border.color:Theme.ring}
    GridView{
        id:grid;objectName:"zoneGrid";anchors.fill:parent;anchors.bottomMargin:zone.notice?24:0
        clip:true;cacheBuffer:zone.moving>=0?10000:188;boundsBehavior:Flickable.StopAtBounds
        cellWidth:Math.max(1,(width-10)/Math.max(1,Math.floor((width-10)/88)));cellHeight:94
        model:zone.dataRow.links||[]
        interactive:zone.moving<0
        ScrollBar.vertical:ScrollBar{}
        Keys.onReturnPressed:if(zone.chosen>=0)zone.openItem(zone.chosen)
        Label{anchors.centerIn:parent;visible:grid.count===0;text:"拖入文件或文件夹";color:Theme.ink}
        delegate:Item{
            id:tile;required property int index;required property var modelData
            width:grid.cellWidth;height:grid.cellHeight
            Rectangle{
                anchors.fill:parent;anchors.margins:3;radius:12
                color:zone.chosen===tile.index?Theme.highlight:mouse.containsMouse?Theme.hoverTint:"transparent"
                border.color:zone.targetIndex===tile.index?Theme.ring:"transparent";border.width:2
                opacity:zone.moving===tile.index ? 0.45 : 1
                Image{
                    id:art;anchors.horizontalCenter:parent.horizontalCenter;y:5;width:40;height:40
                    source:backend.desktopPins.fileIcon(zone.dataRow.id,tile.modelData.path);fillMode:Image.PreserveAspectFit;smooth:true
                    PinGlyph{visible:!art.source.toString();anchors.centerIn:parent}
                }
                Text{
                    y:49;width:parent.width-6;x:3;horizontalAlignment:Text.AlignHCenter
                    text:tile.modelData.name;textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight
                    color:Theme.ink;font.pixelSize:12;font.weight:Font.Medium
                }
            }
            MouseArea{
                id:mouse;preventStealing:true;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton
                property point origin
                ToolTip.visible:containsMouse && !pressed && zone.moving<0 && !context.visible
                ToolTip.delay:650;ToolTip.text:tile.modelData.path
                onPressed:e=>{
                    grid.forceActiveFocus();zone.chosen=tile.index;zone.notice=""
                    origin=Qt.point(e.x,e.y)
                    if(e.button===Qt.RightButton)context.popup()
                }
                onDoubleClicked:e=>{if(e.button===Qt.LeftButton)zone.openItem(tile.index)}
                onPositionChanged:e=>{
                    if(!(pressedButtons & Qt.LeftButton))return
                    if(zone.moving<0 && Math.hypot(origin.x-e.x,origin.y-e.y)<7)return
                    zone.moving=tile.index
                    let p=mapToItem(grid,e.x,e.y)
                    ghost.x=p.x-20;ghost.y=p.y-20;ghost.source=art.source
                    zone.targetIndex=grid.indexAt(p.x,p.y+grid.contentY)
                }
                onCanceled:{zone.moving=-1;zone.targetIndex=-1}
                onReleased:e=>{
                    let a=zone.moving,b=zone.targetIndex
                    zone.moving=-1;zone.targetIndex=-1
                    if(a>=0 && b>=0 && a!==b){let owner=zone;if(backend.desktopPins.reorder(owner.dataRow.id,a,b)&&owner)owner.chosen=b}
                }
            }
        }
    }
    Image{id:ghost;visible:zone.moving>=0;width:40;height:40;opacity:.85}
    Timer{
        running:zone.moving>=0;repeat:true;interval:45
        onTriggered:{
            let dy=ghost.y<0?-12:ghost.y+40>grid.height?12:0
            if(dy){
                grid.contentY=Math.max(0,Math.min(grid.contentHeight-grid.height,grid.contentY+dy))
                zone.targetIndex=grid.indexAt(ghost.x+20,grid.contentY+Math.max(1,Math.min(grid.height-1,ghost.y+20)))
            }
        }
    }
    Label{anchors.bottom:parent.bottom;visible:!!zone.notice;text:zone.notice;font.pixelSize:12;color:Theme.warning}
    GlassMenu{
        id:context
        GlassMenuItem{text:"打开";onTriggered:zone.openItem(zone.chosen)}
        GlassMenuItem{text:"打开所在目录";onTriggered:if(!backend.desktopPins.linkAction(zone.dataRow.id,zone.chosen,false))zone.notice="路径已失效"}
        GlassMenuItem{text:"复制路径";onTriggered:backend.copyClip(zone.dataRow.links[zone.chosen].path)}
        GlassMenuItem{text:"移出分区";onTriggered:{backend.desktopPins.linkAction(zone.dataRow.id,zone.chosen,true);zone.chosen=-1}}
    }
}