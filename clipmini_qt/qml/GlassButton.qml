import QtQuick
import QtQuick.Controls

Button {
    id: control
    property bool accent: false
    property bool navigation:!!glyph
    property bool destructive:false
    property string glyph:""
    leftPadding:glyph?42:padding
    Canvas{
        visible:!!control.glyph;anchors.left:parent.left;anchors.leftMargin:14;anchors.verticalCenter:parent.verticalCenter
        width:20;height:20
        property color ink:control.accent?"white":Theme.accent
        onInkChanged:requestPaint()
        onPaint:{
            let c=getContext("2d")
            c.reset();c.strokeStyle=ink;c.lineWidth=1.55;c.lineCap="round";c.lineJoin="round"
            function line(a,b,x,y){c.moveTo(a,b);c.lineTo(x,y)}
            function box(x,y,w,h){c.roundedRect(x,y,w,h,3,3)}
            c.beginPath()
            switch(control.glyph){
            case "check":c.arc(10,10,7.5,0,Math.PI*2);line(6,10,9,13);c.lineTo(14,7);break
            case "search":c.arc(8,8,5.8,0,Math.PI*2);line(12.5,12.5,17,17);break
            case "history":c.arc(10,10,7,3.8,Math.PI*3);line(10,6,10,10);c.lineTo(13,12);line(3,13,3,10);c.lineTo(6,11);break
            case "clip":box(3,4,14,14);box(7,2,6,4);line(7,10,13,10);line(7,14,11,14);break
            case "chat":box(2,3,16,12);line(6,15,6,18);c.lineTo(10,15);line(6,9,14,9);break
            case "report":line(3,17,17,17);line(5,13,5,9);line(10,13,10,4);line(15,13,15,7);break
            case "settings":line(3,6,17,6);line(3,14,17,14);line(7,3,7,9);line(13,11,13,17);break
            case "note":box(3,2,14,16);line(6,7,14,7);line(6,11,12,11);break
            }
            c.stroke()
        }
    }
    scale: down ? .96 : 1
    Behavior on scale { enabled:Theme.motion; NumberAnimation { duration:Theme.duration; easing.type:Easing.OutCubic } }
    implicitHeight: 36
    padding: 10
    font.weight: Font.Medium
    HoverHandler{cursorShape:Qt.PointingHandCursor}
    font.pixelSize: 13
    contentItem: Text {
        textFormat:Text.PlainText
        text: control.text
        color: !control.enabled ? Theme.hint : control.accent ? "#ffffff" : control.destructive?Theme.warning:Theme.ink
        horizontalAlignment: control.glyph?Text.AlignLeft:Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        font: control.font
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 11
        color: control.accent ? (control.down ? "#2868c4" : Theme.selected) : (control.down ? Theme.pressed : control.hovered ? Theme.hover : control.navigation?"transparent":Theme.button)
        border.color:control.visualFocus || control.hovered?Theme.ring:control.navigation||control.accent?"transparent":Theme.outline
        border.width:control.visualFocus?2:1
        opacity: control.enabled ? 1 : 0.4
        Behavior on color { enabled:Theme.motion; ColorAnimation { duration: Theme.duration } }
    }
}
