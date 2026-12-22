import QtQuick
Item {
    id: lens
    property bool tracking:true
    property string surface:"main"
    property string underlay:""
    readonly property bool compiled:shader.compiled
    property real radius: 26
    property bool active: GraphicsInfo.api !== GraphicsInfo.Software && backend.tools.prefs.glass
    property bool warm: Theme.warm
    property bool night: Theme.dark
    property color sky: night?"#223b59":warm?"#f7d7bd":"#bddcff"
    property color mist: night?"#162439":warm?"#fff5e6":"#e9f7ff"
    readonly property bool secondary:surface==="floating" || surface==="clipboard"
    readonly property bool nativeGlass:secondary && !(surface==="floating" && backend.tools.prefs.desktop)
    FrostPane{anchors.fill:parent;radius:lens.radius;visible:lens.secondary;useSystem:lens.nativeGlass}
    HoverHandler { id: cursor }
    Item {
        anchors.fill:parent
        opacity:lens.secondary?(!backend.tools.prefs.glass?0:lens.nativeGlass && Qt.platform.os==="windows"?.19:1):1
    Rectangle {
        id: backdrop
        anchors.fill:parent
        radius:lens.radius
        gradient:Gradient {
            GradientStop {position:0;color:lens.sky}
            GradientStop {position:.48;color:lens.mist}
            GradientStop {position:1;color:lens.night?"#252e47":lens.warm?"#efccc3":"#ccdaff"}
        }
        Image {
            id:liveImage
            objectName:"underlayFrame"
            anchors.fill:parent
            source:lens.active?lens.underlay:""
            cache:false
            asynchronous:false
            smooth:true
            visible:status===Image.Ready && shader.compiled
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
    ShaderEffectSource { id: texture; sourceItem:backdrop; hideSource:lens.active && shader.status!==ShaderEffect.Error; visible:false; live:lens.active && lens.visible }
    ShaderEffect {
        id:shader
        objectName:"lensShader"
        property bool compiled: status===ShaderEffect.Compiled
        anchors.fill:parent
        visible:lens.active
        property variant source:texture
        property vector2d extent:Qt.vector2d(width,height)
        property vector2d pointer:Qt.vector2d(lightTarget.x,lightTarget.y)
        property point lightTarget:Theme.motion && lens.tracking && cursor.hovered ? Qt.point(cursor.point.position.x/Math.max(width,1)-.5,cursor.point.position.y/Math.max(height,1)-.5):Qt.point(-.4,-.6)
        Behavior on lightTarget {enabled:Theme.motion && lens.active && !lens.secondary; PropertyAnimation {duration:155;easing.type:Easing.OutQuart}}
        property real tone:lens.night?-1:lens.warm?1:0
        property real corner:lens.radius
        property real desktopMix:liveImage.visible?1:0
        property real power:backend.tools.prefs.strength
        fragmentShader:lens.active ? backend.tools.lensShader(lens.surface) : ""
    }
    }
    Rectangle{
        width:Math.max(0,parent.width-lens.radius*2);height:1;y:1;anchors.horizontalCenter:parent.horizontalCenter
        opacity:lens.night?.38:.74
        gradient:Gradient{
            orientation:Gradient.Horizontal
            GradientStop{position:0;color:"#00ffffff"}
            GradientStop{position:Math.min(.97,Math.max(.03,shader.lightTarget.x+.5));color:"#ffffff"}
            GradientStop{position:1;color:"#00ffffff"}
        }
    }
    Rectangle { anchors.fill: parent; radius:lens.radius; color:"transparent"; border.color:lens.night?"#4aaccbef":"#afffffff"; border.width:1 }
}
