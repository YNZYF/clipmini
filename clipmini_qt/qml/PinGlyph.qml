import QtQuick

// Small vector glyphs rasterized at 3x for smooth high-DPI edges.
Item {
    id:root
    property string shape:"text"
    property color ink:Theme.secondary
    implicitWidth:18;implicitHeight:18
    onShapeChanged:art.requestPaint()
    onInkChanged:art.requestPaint()
    Canvas {
        id:art;anchors.centerIn:parent;width:54;height:54;scale:1/3
        antialiasing:true
        onPaint:{
            let c=getContext("2d")
            c.reset();c.scale(3,3);c.strokeStyle=root.ink;c.lineWidth=1.4
            c.lineCap="round";c.lineJoin="round"
            function line(x,y,a,b){c.moveTo(x,y);c.lineTo(a,b)}
            function rect(x,y,w,h,r){c.roundedRect(x,y,w,h,r,r)}
            c.beginPath()
            switch(root.shape){
            case "text":rect(3.5,2,11,14,2);line(6,6,12,6);line(6,9,12,9);line(6,12,10,12);break
            case "task":rect(2.6,2.6,12.8,12.8,3);line(5.7,9,8,11.3);c.lineTo(12.5,6.7);break
            case "image":rect(2,3,14,12,2.5);c.moveTo(7.4,6.8);c.arc(6.1,6.8,1.3,0,Math.PI*2);line(3.8,13,8.2,9.3);c.lineTo(11,11.7);c.lineTo(13.5,9);c.lineTo(16,11.8);break
            case "pin":c.moveTo(6,2.6);c.lineTo(12,2.6);c.lineTo(11.3,7.2);c.lineTo(14,10);c.lineTo(14,11.2);c.lineTo(4,11.2);c.lineTo(4,10);c.lineTo(6.7,7.2);c.closePath();line(9,11.2,9,16);break
            case "copy":rect(6,6,10,10,2);c.moveTo(3,12);c.lineTo(2,12);c.lineTo(2,4);c.quadraticCurveTo(2,2,4,2);c.lineTo(12,2);c.lineTo(12,3);break
            case "trash":line(2,5,16,5);line(7,2,11,2);line(4,5,5,16);c.lineTo(13,16);c.lineTo(14,5);line(8,8,8,13);line(10,8,10,13);break
            case "close":line(5,5,13,13);line(13,5,5,13);break
            case "check":line(3.4,9.1,7.2,12.9);c.lineTo(14.5,5.3);break
            case "view":c.moveTo(1.7,9);c.quadraticCurveTo(9,.2,16.3,9);c.quadraticCurveTo(9,17.8,1.7,9);c.closePath();c.moveTo(11.3,9);c.arc(9,9,2.3,0,Math.PI*2);break
            case "hide":c.moveTo(1.7,9);c.quadraticCurveTo(9,.2,16.3,9);c.quadraticCurveTo(9,17.8,1.7,9);c.closePath();line(3,3,15,15);break
            case "resize":line(7,15,15,7);line(11,15,15,11);break
            }
            c.stroke()
        }
    }
}
