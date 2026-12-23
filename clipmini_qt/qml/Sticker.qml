import QtQuick
import QtQuick.Controls
import QtQuick.Window
Window{
    id:card
    objectName:"desktopSticker"
    transientParent:null
    flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color:"transparent"
    title:"轻记 · 桌面贴图"
    required property string fileKey
    required property url imageUrl
    property string memoryId:""
    width:360;height:265
    onClosing:card.destroy()
    Shortcut{sequence:"Escape";onActivated:card.close()}
    function zoom(f){
        let maxW=Screen.desktopAvailableWidth*.9,maxH=Screen.desktopAvailableHeight*.9
        let aspect=photo.implicitWidth/Math.max(1,photo.implicitHeight)
        width=Math.min(maxW,Math.max(185,Math.round(width*f)))
        height=Math.min(maxH,Math.max(110,Math.round((width-10)/aspect)+10))
    }
    Rectangle{
        anchors.fill:parent;radius:13;antialiasing:true;color:Theme.sheet;border.color:Theme.stroke
        Image{
            id:photo;anchors.fill:parent;anchors.margins:5;source:card.imageUrl
            sourceSize.width:1800;cache:false;asynchronous:true;fillMode:Image.PreserveAspectFit
            onStatusChanged:if(status===Image.Ready)card.zoom(1)
        }
        MouseArea{
            id:drag;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.OpenHandCursor
            onPressed:card.startSystemMove()
            onWheel:e=>card.zoom(e.angleDelta.y>0?1.12:1/1.12)
        }
        HoverHandler{id:hover}
        Row{
            anchors.right:parent.right;anchors.top:parent.top;anchors.margins:6;spacing:4
            visible:hover.hovered || photo.status!==Image.Ready || intro.running
            Timer{id:intro;running:true;interval:1800}
            GlassButton{text:"复制";enabled:photo.status===Image.Ready;onClicked:if(card.memoryId)backend.memory.copy(card.memoryId);else backend.copyClip(card.fileKey)}
            GlassButton{text:"关闭";onClicked:card.close()}
        }
        Label{anchors.centerIn:parent;visible:photo.status===Image.Error;text:"原图已失效";color:Theme.warning}
    }
}
