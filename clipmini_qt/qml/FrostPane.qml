import QtQuick
import QtQuick.Window
Rectangle{
    id:pane
    property var host:Window.window
    property var exclude:null
    property bool useSystem:true
    readonly property bool allowed:host && host!==exclude && host.visible && visible && useSystem && backend.tools.prefs.glass && Qt.platform.os==="windows"
    property bool applied:false
    property var boundWindow:null
    readonly property string bounds:host && host.visible && visible ?
        [host.width,host.height,host.screen?host.screen.devicePixelRatio:1,Theme.dark].join("/"):""
    function releaseBackdrop(){
        settle.stop()
        if(boundWindow && applied && boundWindow.visible)backend.services.frost(boundWindow,false)
        applied=false
        boundWindow=null
    }
    function refresh(){
        releaseBackdrop()
        if(allowed && bounds)settle.restart()
    }
    // Coalesce resize events. No DWM calls per frame, and never blur during a drag.
    Timer{
        id:settle;interval:48
        onTriggered:if(pane.allowed && pane.bounds){
            pane.boundWindow=pane.host
            pane.applied=backend.services.frost(pane.host,true)
        }
    }
    onBoundsChanged:refresh()
    onAllowedChanged:refresh()
    onHostChanged:refresh()
    Component.onCompleted:refresh()
    radius:23
    color:!backend.tools.prefs.glass ? Theme.sheet : applied?Theme.frost:Theme.sheet
    border.color:Theme.stroke
    Rectangle{anchors.fill:parent;anchors.margins:1;radius:Math.max(0,parent.radius-1)
        gradient:Gradient{GradientStop{position:0;color:Theme.dark?"#13ffffff":"#45ffffff"}
            GradientStop{position:.5;color:"transparent"}GradientStop{position:1;color:Theme.foot}}}
    Rectangle{anchors.horizontalCenter:parent.horizontalCenter;width:Math.max(0,parent.width-2*parent.radius);height:1;color:Theme.glaze}
}
