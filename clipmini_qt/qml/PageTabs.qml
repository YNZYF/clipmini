import QtQuick
import QtQuick.Controls

ListView {
    id:tabs
    objectName:"pageTabs"
    orientation:ListView.Horizontal
    clip:true;spacing:5
    model:backend.tools.spacePages
    visible:count>2
    property bool moving:false
    currentIndex:model.findIndex(p=>p.id===backend.pageId)
    onCurrentIndexChanged:Qt.callLater(reveal)
    function reveal(){if(!moving && currentIndex>=0)positionViewAtIndex(currentIndex,ListView.Contain)}
    delegate:Rectangle{
        id:chip
        required property var modelData
        required property int index
        property bool selected:modelData.id===backend.pageId
        width:108;height:32;radius:14
        color:selected?Theme.selected:hover.hovered?Theme.hover:Theme.card
        border.color:Theme.stroke
        Label{
            anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:chip.index>=2?26:9
            verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight;textFormat:Text.PlainText
            text:chip.modelData.title;color:chip.selected?"white":Theme.ink;font.pixelSize:12
        }
        HoverHandler{id:hover}
        TapHandler{onTapped:backend.selectPage(chip.modelData.id)}
        Label{
            visible:chip.index>=2;text:"⠿";anchors.right:parent.right;anchors.rightMargin:4
            width:22;height:parent.height;verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter
            color:chip.selected?"white":Theme.secondary
            MouseArea{
                id:handle;objectName:"pageGrip"+chip.index;anchors.fill:parent;preventStealing:true
                cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                property real start
                onPressed:event=>{tabs.moving=true;start=mapToItem(tabs.contentItem,event.x,event.y).x}
                onPositionChanged:event=>{
                    if(!pressed)return
                    let next=mapToItem(tabs.contentItem,event.x,event.y).x
                    chip.x+=next-start;start=next
                }
                onReleased:{
                    let dest=Math.min(tabs.count-1,Math.max(2,Math.round(chip.x/113)))
                    chip.x=chip.index*113
                    tabs.moving=false
                    if(dest!==chip.index)backend.tools.reorderPage(chip.modelData.id,dest-2)
                }
                onCanceled:{tabs.moving=false;chip.x=chip.index*113}
            }
        }
        z:handle.pressed?3:1
    }
}
