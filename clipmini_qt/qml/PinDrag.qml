import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Dedicated drag handle preserves selection, scrolling and quick-paste clicks.
Rectangle {
    id:handle
    readonly property var localColors:Theme.forWindow(Window.window)
    required property string pinKind
    required property string key
    property string memoryId:""
    property string feedback:""
    signal pinned()
    implicitWidth:30;implicitHeight:30;radius:9;antialiasing:true
    color:gesture.pressed?handle.localColors.hoverTint:gesture.containsMouse?handle.localColors.mist:"transparent"
    Accessible.role:Accessible.Button
    Accessible.name:"钉到桌面"
    Accessible.onPressAction:handle.drop()
    ActionBadge{objectName:"pinBadge";anchors.centerIn:parent;kind:"pin";width:19;height:19}
    function drop(){
        let a=backend.tools.clipArea()
        let ok=pinKind==="task"?backend.desktopPins.pinTask(key,a.cx,a.cy)
                               :backend.desktopPins.pinClip(key,memoryId,a.cx,a.cy)
        feedback=ok?"已钉到桌面":backend.desktopPins.cards.length>=20?"已满 20 个，请先关闭一个":"无法创建贴签"
        notice.restart()
        if(ok)pinned()
    }
    MouseArea{
        id:gesture;anchors.fill:parent;hoverEnabled:true
        cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
        preventStealing:true
        onPressed:backend.desktopPins.setDragging(true)
        onReleased:{handle.drop();backend.desktopPins.setDragging(false)}
        onCanceled:backend.desktopPins.setDragging(false)
    }
    Component.onDestruction:if(gesture.pressed)backend.desktopPins.setDragging(false)
    Timer{id:notice;interval:1700}
    ToolTip.visible:notice.running || (gesture.containsMouse && !gesture.pressed)
    ToolTip.delay:notice.running?0:350
    ToolTip.text:notice.running?feedback:"点击或拖到桌面 · 最多 20 个"
}
