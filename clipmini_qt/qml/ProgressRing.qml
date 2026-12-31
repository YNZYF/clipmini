import QtQuick
import QtQuick.Controls

Item{
    id:ring;objectName:"progressRing"
    readonly property var localColors:Theme.forWindow(Window.window)
    property var items:[]
    readonly property int total:items.length
    readonly property int done:items.filter(x=>x.done).length
    visible:total>0
    implicitWidth:34;implicitHeight:34
    Accessible.name:"子任务 "+done+"/"+total
    Canvas{
        anchors.fill:parent
        property real fraction:ring.total?ring.done/ring.total:0
        property color ink:fraction===1?ring.localColors.success:ring.localColors.accent
        property color base:ring.localColors.hint
        onInkChanged:requestPaint()
        onBaseChanged:requestPaint()
        onFractionChanged:requestPaint()
        onPaint:{
            let c=getContext("2d");c.reset();c.lineWidth=3;c.lineCap="round"
            c.strokeStyle=base;c.globalAlpha=.2;c.beginPath();c.arc(17,17,14,0,2*Math.PI);c.stroke()
            if(fraction>0){c.globalAlpha=1;c.strokeStyle=ink;c.beginPath();c.arc(17,17,14,-Math.PI/2,(2*fraction-.5)*Math.PI);c.stroke()}
        }
    }
    Label{anchors.centerIn:parent;text:ring.done+"/"+ring.total;color:ring.localColors.ink;font.pixelSize:10}
}
