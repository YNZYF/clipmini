import QtQuick
Canvas{
    property bool marked:false
    property real fraction:marked?1:0
    Behavior on fraction{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    onFractionChanged:requestPaint()
    onPaint:{
        let c=getContext("2d"),t=fraction
        c.reset()
        if(t<=0)return
        c.scale(width/24,height/24)
        c.lineWidth=2.4;c.lineCap="round";c.strokeStyle="white"
        c.beginPath();c.moveTo(6,12)
        c.lineTo(6+4*Math.min(1,t*3),12+4*Math.min(1,t*3))
        if(t>1/3)c.lineTo(10+8*(t*1.5-.5),16-9*(t*1.5-.5))
        c.stroke()
    }
}
