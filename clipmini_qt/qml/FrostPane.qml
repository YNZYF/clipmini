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
    function sync(){
        if(boundWindow && (boundWindow!==host || !allowed)){
            if(boundWindow.visible)backend.services.frost(boundWindow,false)
            boundWindow=null
            applied=false
        }
        if(host && host!==exclude && host.visible && visible && !allowed && Qt.platform.os==="windows"){
            backend.services.frost(host,false)
        }
        if(allowed && !boundWindow){
            boundWindow=host
            applied=backend.services.frost(host,true)
        }
    }
    readonly property bool shown:host && host.visible && visible
    onShownChanged:Qt.callLater(sync)
    onAllowedChanged:Qt.callLater(sync)
    onHostChanged:Qt.callLater(sync)
    Component.onCompleted:Qt.callLater(sync)
    radius:23
    color:!backend.tools.prefs.glass ? Theme.sheet : applied?Theme.frost:Theme.dark?"#f3192638":"#f5fff3e7"
    border.color:Theme.stroke
    Rectangle{anchors.fill:parent;anchors.margins:1;radius:Math.max(0,parent.radius-1)
        gradient:Gradient{GradientStop{position:0;color:Theme.dark?"#13ffffff":"#45ffffff"}
            GradientStop{position:.5;color:"transparent"}GradientStop{position:1;color:"#09573321"}}}
    Rectangle{anchors.horizontalCenter:parent.horizontalCenter;width:Math.max(0,parent.width-2*parent.radius);height:1;color:Theme.stroke}
}
