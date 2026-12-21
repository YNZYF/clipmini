import QtQuick
import QtQuick.Controls
import QtQuick.Window
Window{
    id:overlay;objectName:"regionCapture";transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint
    color:"transparent";title:"框选识别区域"
    property point start
    property point end
    property string monitor:""
    signal selected(var imageRect)
    function begin(){
        if(grab.running || visible || backend.assistant.panelOpen || backend.assistant.busy)return
        let a=backend.tools.cursorScreen()
        monitor=a.name;x=a.x;y=a.y;width=a.w;height=a.h
        start=end=Qt.point(0,0)
        show();raise();requestActivate()
    }
    Shortcut{sequence:"Escape";onActivated:overlay.hide()}
    onActiveChanged:if(!active && visible)hide()
    Rectangle{anchors.fill:parent;color:"#44203245"}
    Rectangle{
        id:rect;x:Math.min(overlay.start.x,overlay.end.x);y:Math.min(overlay.start.y,overlay.end.y)
        width:Math.abs(overlay.end.x-overlay.start.x);height:Math.abs(overlay.end.y-overlay.start.y)
        color:"#185faaff";border.color:"white";border.width:2
    }
    Label{anchors.horizontalCenter:parent.horizontalCenter;y:18;padding:12;color:"white";text:"拖动框选文字区域 · Esc 取消 · 确认后才发送"
        background:Rectangle{color:"#db152536";radius:15}}
    MouseArea{
        anchors.fill:parent;acceptedButtons:Qt.LeftButton|Qt.RightButton;cursorShape:Qt.CrossCursor
        onPressed:e=>{if(e.button===Qt.RightButton)overlay.hide();else overlay.start=overlay.end=Qt.point(e.x,e.y)}
        onPositionChanged:e=>{if(pressed)overlay.end=Qt.point(Math.max(0,Math.min(width,e.x)),Math.max(0,Math.min(height,e.y)))}
        onReleased:e=>{
            if(e.button!==Qt.LeftButton || !overlay.visible)return
            overlay.hide()
            if(rect.width>=5 && rect.height>=5)grab.restart()
        }
    }
    Timer{id:grab;interval:160;onTriggered:overlay.selected([overlay.monitor,rect.x,rect.y,rect.width,rect.height])}
}
