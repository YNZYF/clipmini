import QtQuick
import QtQuick.Window
Item {
    id: lens
    readonly property var localColors:Theme.forWindow(Window.window)
    property bool tracking:true
    property string surface:"main"
    property string underlay:""
    property Item backdropSource:null
    readonly property bool appRefraction:!!backdropSource && !secondary
    readonly property point sampleOrigin:{const a=x+y+(parent?parent.x+parent.y:0);return appRefraction?mapToItem(backdropSource,0,0):Qt.point(0,0)}
    readonly property bool compiled:!!opticalLayer.item&&opticalLayer.item.compiled
    property real radius: 26
    property bool allowRefraction:true
    readonly property bool refract:allowRefraction && surface==="floating" && backend.tools.prefs.desktop
    readonly property var host:Window.window
    readonly property bool onScreen:visible && host && host.visible && host.visibility!==Window.Minimized
    property bool active: onScreen && GraphicsInfo.api !== GraphicsInfo.Software && backend.tools.prefs.glass && (!secondary || refract)
    readonly property real textureScale:Theme.textureScale(width,height,Screen.devicePixelRatio,760000)
    property point light:Qt.point(-.4,-.6)
    property point pendingLight:light
    function restLight(){lightTick.stop();pendingLight=Qt.point(-.4,-.6);light=pendingLight}
    Timer{
        id:lightTick;interval:16
        onTriggered:if(lens.onScreen&&Theme.motion)lens.light=lens.pendingLight
    }
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion)lens.restLight()}}
    onActiveChanged:if(!active)restLight()
    onTrackingChanged:if(!tracking)restLight()
    property bool night: Theme.dark
    property color sky:lens.localColors.ceramicEdge
    property color mist:lens.localColors.mist
    readonly property bool secondary:surface==="floating" || surface==="clipboard"
    Loader{
        anchors.fill:parent
        active:lens.onScreen&&lens.secondary&&!(lens.refract&&lens.active&&lens.compiled)
        sourceComponent:Component{FrostPane{radius:lens.radius}}
    }
    HoverHandler {
        id:cursor;enabled:lens.onScreen&&lens.tracking&&Theme.motion&&backend.tools.prefs.glass
        onPointChanged:if(hovered){
            lens.pendingLight=Qt.point(point.position.x/Math.max(lens.width,1)-.5,point.position.y/Math.max(lens.height,1)-.5)
            if(!lightTick.running)lightTick.start()
        }
        onHoveredChanged:if(!hovered)lens.restLight()
    }
    // The hidden clipboard/mini windows do not need an unused scene graph,
    // Canvas, shader source or live framebuffer. Instantiate only the
    // decorative surface appropriate to the current rendering backend.
    Loader {
        id:opticalLayer;anchors.fill:parent
        property bool used:false
        // Keep the compiled lens after the first opted-in GPU use; do not
        // allocate the optical layer for ordinary hidden secondary windows.
        active:!lens.secondary||(lens.refract&&lens.active)||used
        visible:!lens.secondary||(lens.refract&&lens.active)
        onLoaded:used=true
        sourceComponent:Component{
        Item{
            readonly property bool compiled:!!gpuLayer.item&&gpuLayer.item.compiled
    Rectangle{
        id: backdrop;antialiasing:true
        anchors.fill:parent
        radius:lens.radius
        visible:!lens.appRefraction || !lens.active || !lens.compiled
        gradient:Gradient {
            GradientStop {position:0;color:lens.sky}
            GradientStop {position:.48;color:lens.mist}
            GradientStop {position:1;color:lens.localColors.ground}
        }
        Image {
            id:liveImage
            objectName:"underlayFrame"
            anchors.fill:parent
            source:lens.active?lens.underlay:""
            cache:false
            asynchronous:false
            smooth:true
            visible:status===Image.Ready && lens.compiled
            opacity:0.82
        }
        Canvas {
            opacity:liveImage.visible?0.10:lens.night?0.14:0.77
            anchors.fill:parent
            property color tint:lens.sky
            onTintChanged:requestPaint()
            onPaint:{
                var c=getContext("2d")
                c.reset()
                c.beginPath(); c.roundedRect(0,0,width,height,lens.radius,lens.radius); c.clip()
                var g=c.createLinearGradient(0,0,width,height)
                g.addColorStop(0,"#57ffffff"); g.addColorStop(.55,"#05ffffff"); g.addColorStop(1,"#85ffffff")
                c.fillStyle=g
                c.beginPath(); c.moveTo(0,height*.28); c.bezierCurveTo(width*.55,height*.6,width*.7,-height*.1,width,height*.16)
                c.lineTo(width,height*.65); c.quadraticCurveTo(width*.55,height*.9,0,height*.64); c.closePath(); c.fill()
                c.strokeStyle="#80ffffff"; c.lineWidth=1.2; c.stroke()
            }
        }
    }
    Loader{
        id:gpuLayer;anchors.fill:parent
        property bool used:false
        active:lens.active||used
        visible:lens.active
        onLoaded:used=true
        sourceComponent:Component{
        Item{
            readonly property bool compiled:shader.compiled
    ShaderEffectSource{
        id:texture;objectName:"lensTexture"
        // When collapsed/disconnected, remove the captured texture and
        // release the large target. Shader compilation itself remains cached.
        sourceItem:lens.active?(lens.appRefraction?lens.backdropSource:backdrop):null
        sourceRect:lens.appRefraction?Qt.rect(lens.sampleOrigin.x,lens.sampleOrigin.y,lens.width,lens.height):Qt.rect(0,0,lens.width,lens.height)
        hideSource:lens.active&&shader.compiled&&!lens.appRefraction
        visible:false;live:lens.active
        // Bounded physical-pixel buffer on scaled displays. Foreground text
        // is never included in the lens texture or refracted.
        textureSize:lens.active?Qt.size(Math.max(1,Math.ceil(lens.width*lens.textureScale)),Math.max(1,Math.ceil(lens.height*lens.textureScale))):Qt.size(1,1)
    }
    ShaderEffect {
        id:shader
        objectName:"lensShader"
        property bool compiled: status===ShaderEffect.Compiled
        anchors.fill:parent
        visible:lens.active
        property variant source:texture
        property vector2d extent:Qt.vector2d(width,height)
        property vector2d pointer:Qt.vector2d(lightTarget.x,lightTarget.y)
        property point lightTarget:lens.light

        property real tone:lens.night?-1:0
        property real corner:lens.radius
        property real desktopMix:lens.appRefraction?2:liveImage.visible?1:0
        property real power:backend.tools.prefs.strength
        fragmentShader:backend.tools.lensShader(lens.surface)
    }
        }
        }
    }
        }
        }
    }
    // Soft inner lip and specular rim: both static when motion is reduced.
    Rectangle{
        anchors.fill:parent;anchors.margins:2;antialiasing:true
        radius:Math.max(0,lens.radius-2);color:"transparent"
        border.width:1;border.color:lens.night?"#406a9fb0":"#72ffffff"
        visible:backend.tools.prefs.glass
    }
    Rectangle{
        width:Math.max(0,parent.width-lens.radius*2);height:2;y:1;anchors.horizontalCenter:parent.horizontalCenter;radius:1
        opacity:backend.tools.prefs.glass?(lens.night?.55:.92):.30
        gradient:Gradient{
            orientation:Gradient.Horizontal
            GradientStop{position:0;color:"#00ffffff"}
            GradientStop{position:Math.min(.97,Math.max(.03,lens.light.x+.5));color:"#ffffff"}
            GradientStop{position:1;color:"#00ffffff"}
        }
    }
    Rectangle{
        visible:backend.tools.prefs.glass
        width:Math.max(0,lens.width-2*lens.radius);height:1;y:Math.max(0,lens.height-2)
        anchors.horizontalCenter:parent.horizontalCenter
        opacity:lens.night?.34:.48
        gradient:Gradient{orientation:Gradient.Horizontal
            GradientStop{position:0;color:"transparent"}
            GradientStop{position:.55;color:lens.localColors.ring}
            GradientStop{position:1;color:"transparent"}
        }
    }
    Rectangle { visible:!lens.secondary || lens.refract; antialiasing:true; anchors.fill: parent; radius:lens.radius; color:"transparent"; border.color:lens.night?"#4aaccbef":"#afffffff"; border.width:1 }
}
