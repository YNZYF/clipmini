import QtQuick
import QtQuick.Window
Rectangle{
    id:pane
    property var host:Window.window
    property var exclude:null
    property bool useSystem:true
    readonly property bool allowed:host && host!==exclude && host.visible && host.visibility!==Window.Minimized
        && visible && useSystem && backend.tools.prefs.glass && Qt.platform.pluginName==="windows"
    property bool applied:false
    property var backing:null
    // A radius r arc meets its 45 degree tangent at .293r. Keep even the
    // rectangular Win10 blur strictly inside that boundary on every monitor.
    readonly property int inset:Math.ceil(radius*.30)+2
    readonly property string bounds:allowed ?
        [host.x,host.y,host.width,host.height,host.screen?host.screen.devicePixelRatio:1,Theme.dark,inset].join("/"):""
    Component{
        id:surface
        Window{
            transientParent:null
            color:"transparent"
            visible:false
            flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
                | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
                | (pane.host && (pane.host.flags & Qt.WindowStaysOnTopHint)?Qt.WindowStaysOnTopHint:0)
        }
    }
    function refresh(){
        settle.stop()
        if(backing && backing.visible)backing.hide()
        applied=false
        if(bounds)settle.restart()
    }
    Timer{
        id:settle;interval:Theme.glassSettle
        onTriggered:{
            if(!pane.allowed || !pane.bounds)return
            if(!pane.backing)pane.backing=surface.createObject(pane)
            let w=pane.backing, host=pane.host
            if(!w)return
            w.x=host.x+pane.inset;w.y=host.y+pane.inset
            w.width=host.width-2*pane.inset;w.height=host.height-2*pane.inset
            w.show()
            pane.applied=backend.services.frost(w,host,pane.inset,Theme.dark)
            if(!pane.applied)w.hide()
        }
    }
    onBoundsChanged:refresh()
    Component.onCompleted:refresh()
    Component.onDestruction:if(backing)backing.hide()
    radius:23
    color:applied?Theme.frost:Theme.sheet
    border.color:Theme.stroke
    Rectangle{anchors.fill:parent;anchors.margins:1;radius:Math.max(0,parent.radius-1)
        gradient:Gradient{GradientStop{position:0;color:Theme.dark?"#13ffffff":"#45ffffff"}
            GradientStop{position:.5;color:"transparent"}GradientStop{position:1;color:Theme.foot}}}
    Rectangle{anchors.horizontalCenter:parent.horizontalCenter;width:Math.max(0,parent.width-2*parent.radius);height:1;color:Theme.glaze}
}
