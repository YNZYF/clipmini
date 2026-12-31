import QtQuick.Controls
import QtQuick
GlassButton {
    id:key
    readonly property var nav:parent
    property string navKey:text
    readonly property bool raised:nav.moving===navKey
    readonly property real position:nav.positionOf(navKey)
    x:nav.horizontal?position:0;y:nav.horizontal?0:position
    width:nav.horizontal?nav.stride-nav.gap:nav.width
    height:nav.cell
    z:raised?8:1
    navSurface:true
    dragArtwork:raised
    actionEffects:false
    customGlyph:!nav.horizontal&&!!glyph
    leftPadding:customGlyph?(width<120?32:43):hasBadge?28:padding
    Loader{
        id:navGlyph
        active:key.customGlyph;visible:active&&!key.confirmed
        anchors.left:parent.left;anchors.leftMargin:key.width<120?6:11;anchors.verticalCenter:parent.verticalCenter
        width:key.width<120?21:25;height:width
        scale:key.artScale
        sourceComponent:Component{
            ColorNavGlyph{
                kind:key.glyph;width:navGlyph.width;height:navGlyph.height
                engaged:move.containsMouse&&!key.raised
                motionAllowed:Theme.motion&&key.visible&&key.enabled&&!key.raised
            }
        }
    }
    Connections{target:key;function onClicked(){Qt.callLater(()=>{if(navGlyph.item&&key.visible&&(key.accent||move.containsMouse))navGlyph.item.play()})}}
    navInk:key.localColors===Theme.miniColors?key.localColors.ink:nav.coverage(navKey,nav.horizontal?x:y)>.56?"white":accent?key.localColors.accent:key.localColors.ink
    scale:1 // keep the clickable rectangle fixed while its neighbours move
    Behavior on x{enabled:Theme.motion&&!key.raised;SpringAnimation{spring:4.4;damping:.36;epsilon:.3}}
    Behavior on y{enabled:Theme.motion&&!key.raised;SpringAnimation{spring:4.4;damping:.36;epsilon:.3}}
    ToolTip.visible:move.containsMouse&&!move.pressed
    ToolTip.delay:key.customGlyph?2400:700
    ToolTip.text:"拖动可调整顺序"
    MouseArea{
        id:move;anchors.fill:parent;hoverEnabled:true;preventStealing:true
        cursorShape:key.raised?Qt.ClosedHandCursor:Qt.PointingHandCursor
        property real origin
        function coord(x,y){
            let p=mapToItem(key.nav,x,y)
            return key.nav.horizontal?p.x:p.y
        }
        onPressed:e=>{origin=coord(e.x,e.y);key.pointerFeedback(true)}
        onPositionChanged:e=>{
            if(!pressed)return
            let n=key.nav,d=coord(e.x,e.y)-origin
            if(!key.raised&&Math.abs(d)<6)return
            let i=n.order.indexOf(key.navKey)
            n.moving=key.navKey
            n.delta=Math.max(-i*n.stride,Math.min((n.keys.length-1-i)*n.stride,d))
            n.dest=i+Math.round(n.delta/n.stride)
        }
        onCanceled:{key.pointerFeedback(false);key.nav.moving=""}
        onReleased:e=>{
            key.pointerFeedback(false)
            if(key.raised)key.nav.finish()
            else if(containsMouse)key.clicked()
        }
    }
}