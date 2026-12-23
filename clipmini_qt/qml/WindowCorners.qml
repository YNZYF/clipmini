import QtQuick
import QtQuick.Window

// The native region leaves space for the painted edge and its alpha ramp.
QtObject {
    id:shape
    required property var host
    required property int radius
    property bool animating:false
    readonly property int actual:!host || animating ? 0 : Math.min(radius,host.width/2,host.height/2)
    readonly property string bounds:!host || !host.visible || host.visibility===Window.Minimized ? ""
        : animating ? "transition" : [host.width,host.height,actual,host.screen?host.screen.devicePixelRatio:1].join("/")
    function apply(){
        if(bounds && host && host.visible)backend.tools.roundWindow(host,actual)
    }
    onBoundsChanged:Qt.callLater(apply)
    Component.onCompleted:Qt.callLater(apply)
}
