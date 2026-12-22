import QtQuick
import QtQuick.Window
Item {
    id:root
    objectName:"liquidBackground"
    readonly property var host:Window.window
    readonly property bool gpu:GraphicsInfo.api!==GraphicsInfo.Software && water.status!==ShaderEffect.Error
    readonly property bool compiled:water.status===ShaderEffect.Compiled
    readonly property bool foreground:visible && host && host.visible && host.active && host.visibility!==Window.Minimized
    readonly property int level:Theme.motion && backend.tools.prefs.background==="液态" ? Theme.flowStrength : 0
    readonly property bool playing:gpu && foreground && level>0
    readonly property bool nightMode:Theme.dark
    property bool ready:false
    property real time:0
    property real mixTime:1
    property real surge:0
    property real ring:1
    property point sampled:Qt.point(-2,-2)
    property point center:Qt.point(.5,.5)
    property double previous:0
    Component.onCompleted:ready=true
    function swell(){if(playing)surge=1}
    function stopEffects(){mixTime=1;surge=0;ring=1;sampled=Qt.point(-2,-2)}
    onNightModeChanged:if(ready && playing){
        center=Theme.themeOrigin
        mixTime=0
    }
    onPlayingChanged:{
        previous=0
        if(playing)swell()
        else stopEffects()
    }
    onLevelChanged:if(level<2){sampled=Qt.point(-2,-2);ring=1}
    // This item has no pointer handlers. Sample the window's passive hover data
    // on a fixed clock; fast mouse movement must not drive the render loop.
    Timer{
        interval:Theme.frameMs;repeat:true;running:root.playing
        onTriggered:{
            const now=Date.now()
            const dt=root.previous?Math.min(70,Math.max(0,now-root.previous)):Theme.frameMs
            root.previous=now
            root.time=(root.time+dt*Theme.phaseSpeed)%(20*Math.PI)
            if(root.mixTime<1)root.mixTime=Math.min(1,root.mixTime+dt/Theme.floodMs)
            if(root.surge>0)root.surge=Math.max(0,root.surge-dt/Theme.waveMs)
            if(root.level===2){
                const pt=Theme.flowPointer
                if(root.ring>=1 && pt.x>=0 && Math.hypot(pt.x-root.sampled.x,pt.y-root.sampled.y)>.002)
                    root.ring=0
                root.sampled=pt
                if(root.ring<1)root.ring=Math.min(1,root.ring+dt/Theme.rippleMs)
            }
        }
    }
    Rectangle{
        anchors.fill:parent;visible:!root.gpu || !root.compiled
        gradient:Gradient{
            GradientStop{position:0;color:Theme.ceramicEdge}
            GradientStop{position:.26;color:Theme.ground}
            GradientStop{position:.76;color:Theme.ground}
            GradientStop{position:1;color:Theme.mist}
        }
    }
    ShaderEffect{
        id:water;objectName:"liquidShader";anchors.fill:parent
        visible:root.gpu
        property real phase:root.time
        property real aspect:width/Math.max(1,height)
        property real strength:root.level
        property real night:root.nightMode?1:0
        property real spread:1-Math.pow(1-root.mixTime,3)
        property real pulse:Math.sin(Math.PI*root.surge)
        property real ripple:root.ring
        property vector2d pointer:Qt.vector2d(root.sampled.x,root.sampled.y)
        property vector2d origin:Qt.vector2d(root.center.x,root.center.y)
        property color porcelain:Theme.porcelain
        property color cobalt:Theme.cobalt
        property color lapis:Theme.lapis
        property color gold:Theme.gold
        property color jade:Theme.jade
        property color clay:Theme.clay
        fragmentShader:GraphicsInfo.api!==GraphicsInfo.Software?backend.tools.liquidShader:""
    }
}
