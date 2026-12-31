import QtQuick
import QtQuick.Controls

Button {
    id: control
    property bool quiet:false
    property bool accent: false
    property bool navSurface:false
    property bool dragArtwork:false
    property color navInk:Theme.ink
    property bool actionEffects:true
    property var cueItem:null
    function stopCue(){
        if(cueItem){let previous=cueItem;cueItem=null;previous.destroy()}
    }
    function effect(kind){
        if(!animated||!actionEffects||destructive)return
        // Capture the real click/hover origin once. A subsequently moving
        // pointer cannot drag an already emitted spark along with it.
        let point=hovered?pointerHover.point.position:Qt.point(width/2,height/2)
        if(!cueItem){
            cueItem=Theme.newCue(control,{mode:kind,radius:Math.min(height/2,quiet?8:12),
                ink:accent?"#eaffffff":Theme.accent,hotspot:point,z:20})
            if(!cueItem)return
            cueItem.anchors.fill=control
            cueItem.ended.connect(control.stopCue)
        }else{
            cueItem.mode=kind;cueItem.hotspot=point
        }
        cueItem.play()
    }
    onHoveredChanged:{if(hovered&&accent&&!quiet)effect("shine");else if(cueItem&&cueItem.mode==="shine")stopCue()}
    onClicked:if(accent&&!quiet)effect("spark")
    enum Tone { Neutral, Save, Pin, Post }
    property int tone: GlassButton.Neutral
    readonly property color fill: navSurface?(dragArtwork?Theme.selected:(accent?"transparent":Qt.rgba(Theme.button.r,Theme.button.g,Theme.button.b,.25))):quiet ? (accent ? Theme.hoverTint : "transparent") : !enabled ? Theme.disabledButton
        : accent ? (tone === GlassButton.Pin ? "#10705d" : Theme.selected) : destructive ? Theme.dangerButton
        : tone === GlassButton.Save ? Theme.saveButton
        : tone === GlassButton.Pin ? Theme.pinButton
        : tone === GlassButton.Post ? Theme.postButton : Theme.button
    readonly property color labelInk: navSurface?(dragArtwork?"white":navInk):quiet ? (accent || (tone===GlassButton.Save && !enabled) ? Theme.accent : hovered?Theme.ink:Theme.secondary) : !enabled ? Theme.secondary
        : accent ? "white" : destructive ? Theme.warning
        : tone === GlassButton.Save ? Theme.saveInk
        : tone === GlassButton.Pin ? Theme.success
        : tone === GlassButton.Post ? Theme.postInk : Theme.ink
    hoverEnabled: true
    property bool destructive:false
    property string glyph:""
    property bool customGlyph:false
    leftPadding:glyph?42:padding
    Canvas{
        antialiasing:true
        scale:control.artScale;visible:!!control.glyph&&!control.confirmed&&!control.customGlyph;anchors.left:parent.left;anchors.leftMargin:14;anchors.verticalCenter:parent.verticalCenter
        width:20;height:20
        property color ink:control.navSurface?control.labelInk:control.accent?"white":Theme.accent
        onInkChanged:if(visible)requestPaint()
        onVisibleChanged:if(visible)requestPaint()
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
            case "convert":line(3,6,16,6);line(12,2,16,6);c.lineTo(12,10);line(17,14,4,14);line(8,10,4,14);c.lineTo(8,18);break
            case "note":box(3,2,14,16);line(6,7,14,7);line(6,11,12,11);break
            }
            c.stroke()
        }
    }
    // Animate the artwork, keeping the hit rectangle stable at its edges.
    property real pressure: 0
    readonly property real artScale: dragArtwork?Theme.dragLift:1 - pressure * (1 - Theme.press)
    readonly property bool animated: Theme.motion && visible && enabled
    onAnimatedChanged: if (!animated) { recoil.stop(); pressure = 0; stopCue() }
    function pointerFeedback(held) {
        recoil.stop()
        if (!animated) { pressure = 0; return }
        if (held) pressure=1
        else recoil.start()
    }
    onDownChanged:pointerFeedback(down)
    NumberAnimation {
        id: recoil; target: control; property: "pressure"; to: 0
        duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve
    }
    property bool confirmed:false
    function confirm(){
        confirmed=true
        effect("spark")
        resetFeedback.restart()
        if(Theme.motion){pop.stop();pop.from=tick.visible&&tick.scale<1?Math.max(Theme.markScale,tick.scale):Theme.markScale;pop.start()}
        else {pop.stop();tick.scale=1}
    }
    Accessible.description:confirmed?"操作成功":""
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion){pop.stop();tick.scale=1}}}
    Timer{id:resetFeedback;interval:Theme.confirmMs;onTriggered:control.confirmed=false}
    Text{
        id:tick;anchors.centerIn:parent;text:"✓";color:"white";visible:control.confirmed
        font.pixelSize:17;font.bold:true
        NumberAnimation{id:pop;target:tick;property:"scale";to:1;duration:Theme.bounce;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve}
    }
    implicitHeight: quiet?28:33
    padding: quiet?4:9
    font.weight: Font.Medium
    HoverHandler{id:pointerHover;cursorShape:Qt.PointingHandCursor}
    font.pixelSize: quiet?12:13
    contentItem: Text {
        scale: control.artScale
        textFormat:Text.PlainText
        text: control.text
        opacity:control.confirmed?0:1
        color: control.labelInk
        horizontalAlignment: control.glyph?Text.AlignLeft:Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        font: control.font
        elide: Text.ElideRight
    }
    background: Rectangle {
        scale: control.artScale
        radius: Math.min(height/2,control.quiet?8:12)
        antialiasing:true
        color: control.navSurface ? (control.dragArtwork?Theme.selected:control.hovered?Theme.hoverTint:control.fill) : control.confirmed ? Theme.confirmed : control.quiet && control.down ? Theme.highlight : control.down ? Qt.darker(control.fill, 1.14)
            : control.hovered && control.enabled ? Qt.tint(control.fill, Theme.hoverTint)
            : !control.quiet&&!control.accent&&control.enabled?Qt.tint(control.fill,Theme.dark?"#08ffffff":"#42ffffff"):control.fill
        Rectangle{
            anchors.fill:parent;anchors.margins:1;radius:Math.max(0,parent.radius-1)
            visible:control.enabled&&!control.quiet&&!control.down&&!control.navSurface
            gradient:Gradient{
                GradientStop{position:0;color:control.accent?"#1effffff":Theme.dark?"#0fffffff":"#55ffffff"}
                GradientStop{position:1;color:"transparent"}
            }
        }
        border.color: control.navSurface?(control.dragArtwork?Theme.ring:control.visualFocus?Theme.ring:"transparent"):control.quiet && !control.visualFocus ? "transparent" : control.visualFocus || (control.hovered && control.enabled) ? Theme.ring
            : control.accent && control.enabled ? control.fill : Qt.rgba(Theme.outline.r,Theme.outline.g,Theme.outline.b,Theme.dark?.22:.13)
        border.width:control.visualFocus||control.dragArtwork?2:1
        Behavior on color { enabled:control.animated && !control.down && !control.accent; ColorAnimation { duration: Theme.feedback } }
    }
}
