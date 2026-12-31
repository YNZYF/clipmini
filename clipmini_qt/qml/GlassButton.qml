import QtQuick
import QtQuick.Controls
import "ActionIcons.js" as ActionIcons

Button {
    id: control
    readonly property var localColors:Theme.forWindow(Window.window)
    property bool quiet:false
    property bool accent: false
    property bool navSurface:false
    property bool dragArtwork:false
    property color navInk:control.localColors.ink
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
                ink:accent?"#eaffffff":control.localColors.accent,hotspot:point,z:20})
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
    readonly property color fill: navSurface?(dragArtwork?control.localColors.selected:(accent?"transparent":Qt.rgba(control.localColors.button.r,control.localColors.button.g,control.localColors.button.b,.25))):quiet ? (accent ? control.localColors.hoverTint : "transparent") : !enabled ? control.localColors.disabledButton
        : accent ? (tone === GlassButton.Pin ? "#10705d" : control.localColors.selected) : destructive ? control.localColors.dangerButton
        : tone === GlassButton.Save ? control.localColors.saveButton
        : tone === GlassButton.Pin ? control.localColors.pinButton
        : tone === GlassButton.Post ? control.localColors.postButton : control.localColors.button
    readonly property color labelInk: navSurface?(dragArtwork?"white":navInk):quiet ? (accent || (tone===GlassButton.Save && !enabled) ? control.localColors.accent : hovered?control.localColors.ink:control.localColors.secondary) : !enabled ? control.localColors.secondary
        : accent ? "white" : destructive ? control.localColors.warning
        : tone === GlassButton.Save ? control.localColors.saveInk
        : tone === GlassButton.Pin ? control.localColors.success
        : tone === GlassButton.Post ? control.localColors.postInk : control.localColors.ink
    hoverEnabled: true
    property bool destructive:false
    property string glyph:""
    property bool customGlyph:false
    readonly property string badgeKind:ActionIcons.kindFor(text,glyph,destructive)
    readonly property bool hasBadge:!customGlyph&&!!badgeKind
    readonly property bool bareSymbol:ActionIcons.symbol(text)
    // Keep the label's natural width and paddings independent from the
    // compact presentation. A fixed narrow rail can display the same badge
    // with a full accessible name/tooltip, without creating a sizing loop.
    readonly property bool badgeOnly:hasBadge&&(bareSymbol||
        (width>0&&contentItem&&width<contentItem.implicitWidth+leftPadding+rightPadding-1))
    leftPadding:customGlyph?42:hasBadge&&!bareSymbol?Math.max(28,padding+18):padding
    rightPadding:hasBadge&&!bareSymbol?Math.max(7,padding):padding
    ActionBadge{
        objectName:"actionBadge";kind:control.hasBadge?control.badgeKind:"";available:control.enabled
        visible:control.hasBadge&&!control.confirmed&&control.width>=14&&control.height>=14
        width:Math.max(0,Math.min(control.quiet?19:21,control.width-4,control.height-4));height:width
        anchors.left:control.badgeOnly?undefined:parent.left
        anchors.leftMargin:control.quiet?4:6
        anchors.horizontalCenter:control.badgeOnly?parent.horizontalCenter:undefined
        anchors.verticalCenter:parent.verticalCenter
        scale:control.artScale
    }
    Accessible.name:control.text
    ToolTip.visible:badgeOnly&&hovered&&enabled
    ToolTip.delay:450
    ToolTip.text:control.text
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
        opacity:control.confirmed||control.badgeOnly?0:1
        color: control.labelInk
        horizontalAlignment: control.hasBadge&&!control.badgeOnly||control.customGlyph?Text.AlignLeft:Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        font: control.font
        elide: Text.ElideRight
    }
    background: Rectangle {
        scale: control.artScale
        radius: Math.min(height/2,control.quiet?8:12)
        antialiasing:true
        color: control.navSurface ? (control.dragArtwork?control.localColors.selected:control.hovered?control.localColors.hoverTint:control.fill) : control.confirmed ? Theme.confirmed : control.quiet && control.down ? control.localColors.highlight : control.down ? Qt.darker(control.fill, 1.14)
            : control.hovered && control.enabled ? Qt.tint(control.fill, control.localColors.hoverTint)
            : !control.quiet&&!control.accent&&control.enabled?Qt.tint(control.fill,Theme.dark?"#08ffffff":"#42ffffff"):control.fill
        Rectangle{
            anchors.fill:parent;anchors.margins:1;radius:Math.max(0,parent.radius-1)
            visible:control.enabled&&!control.quiet&&!control.down&&!control.navSurface
            gradient:Gradient{
                GradientStop{position:0;color:control.accent?"#1effffff":Theme.dark?"#0fffffff":"#55ffffff"}
                GradientStop{position:1;color:"transparent"}
            }
        }
        border.color: control.navSurface?(control.dragArtwork?control.localColors.ring:control.visualFocus?control.localColors.ring:"transparent"):control.quiet && !control.visualFocus ? "transparent" : control.visualFocus || (control.hovered && control.enabled) ? control.localColors.ring
            : control.accent && control.enabled ? control.fill : Qt.rgba(control.localColors.outline.r,control.localColors.outline.g,control.localColors.outline.b,Theme.dark?.22:.13)
        border.width:control.visualFocus||control.dragArtwork?2:1
        Behavior on color { enabled:control.animated && !control.down && !control.accent; ColorAnimation { duration: Theme.feedback } }
    }
}
