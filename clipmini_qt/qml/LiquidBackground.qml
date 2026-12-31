import QtQuick
import QtQuick.Window
Item {
    id:root
    readonly property var localColors:Theme.forWindow(Window.window)
    objectName:"liquidBackground"
    readonly property var host:Window.window
    readonly property bool gpuAvailable:GraphicsInfo.api!==GraphicsInfo.Software
    readonly property bool gpu:gpuAvailable&&(!waterLoader.item||waterLoader.item.status!==ShaderEffect.Error)
    readonly property bool compiled:!!waterLoader.item&&waterLoader.item.status===ShaderEffect.Compiled
    readonly property bool foreground:visible && host && host.visible && host.active && host.visibility!==Window.Minimized
    readonly property int level:Theme.motion && backend.tools.prefs.background==="液态" ? Theme.flowStrength : 0
    readonly property bool playing:gpu && foreground && level>0
    readonly property bool nightMode:Theme.dark
    readonly property int requested:backend.tools.prefs.background==="液态"?Theme.effectIndex:-1
    property int displayed:0
    property real fade:1
    property real hitLife:0
    property real impactX:.5
    property point trailPoint:Qt.point(.5,.5)
    property real trailLife:0
    function react(){
        if(!playing || level!==2 || displayed!==5)return
        const x=Theme.flowPointer.x
        impactX=x>=0?x:.24+.63*Math.random()
        hitLife=1
    }
    Connections{
        target:backend
        function onClipArrived(value){root.react()}
        function onCopySucceeded(){root.react()}
    }
    onRequestedChanged:if(ready){
        if(!foreground || !Theme.motion || !gpu){displayed=requested;fade=1}
        else if(displayed===requested)fade=1
        else fade=0
    }
    property bool ready:false
    property real time:0
    property real mixTime:1
    property double mixStarted:0
    property real surge:0
    property real ring:1
    property point sampled:Qt.point(-2,-2)
    property point center:Qt.point(.5,.5)
    property double previous:0
    Component.onCompleted:{displayed=requested;ready=true}
    function swell(){if(playing)surge=1}
    function stopEffects(){hitLife=0;trailLife=0;mixTime=1;surge=0;ring=1;sampled=Qt.point(-2,-2)}
    onNightModeChanged:if(ready && playing){
        center=Theme.themeOrigin
        mixStarted=Date.now();mixTime=0
    }
    onPlayingChanged:{
        previous=0
        if(playing)swell()
        else stopEffects()
    }
    onForegroundChanged:if(!foreground){displayed=requested;fade=1}
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion){root.displayed=root.requested;root.fade=1}}}
    onLevelChanged:if(level<2){hitLife=0;trailLife=0;sampled=Qt.point(-2,-2);ring=1}
    // This item has no pointer handlers. Sample the window's passive hover data
    // on a fixed clock; fast mouse movement must not drive the render loop.
    Timer{
        interval:root.level===1?Theme.calmFrameMs:Theme.frameMs;repeat:true;running:root.playing || (root.foreground && root.fade<1 && Theme.motion && root.gpu)
        onTriggered:{
            const now=Date.now()
            // QML timers align to display ticks and may fire early after a stall.
            if(root.previous && now>=root.previous && now-root.previous<34)return
            const elapsed=root.previous?Math.max(0,now-root.previous):Theme.frameMs
            const dt=Math.min(70,elapsed)
            root.previous=now
            if(root.fade<1){
                root.fade=Math.min(1,root.fade+elapsed/Theme.sceneFade)
                if(root.fade>=.5)root.displayed=root.requested
            }
            if(!root.playing)return
            root.time+=dt*Theme.phaseSpeed*(root.level===1?.65:1)
            if(root.hitLife>0)root.hitLife=Math.max(0,root.hitLife-elapsed/Theme.magneticMs)
            if(root.trailLife>0)root.trailLife=Math.max(0,root.trailLife-elapsed/Theme.trailMs)
            if(root.mixTime<1)root.mixTime=Math.min(1,Math.max(0,(now-root.mixStarted)/Theme.floodMs))
            if(root.surge>0)root.surge=Math.max(0,root.surge-elapsed/Theme.waveMs)
            if(root.level===2){
                const pt=Theme.flowPointer
                if(root.ring>=1 && pt.x>=0 && Math.hypot(pt.x-root.sampled.x,pt.y-root.sampled.y)>.002)
                    root.ring=0
                if(root.displayed===10 && pt.x>=0 && Math.hypot(pt.x-root.sampled.x,pt.y-root.sampled.y)>.001){
                    root.trailPoint=root.sampled.x<0?pt:Qt.point(.66*root.trailPoint.x+.34*pt.x,.66*root.trailPoint.y+.34*pt.y)
                    root.trailLife=1
                }
                root.sampled=pt
                if(root.ring<1)root.ring=Math.min(1,root.ring+elapsed/Theme.rippleMs)
            }
        }
    }
    Rectangle{
        radius:Theme.mainCorner;antialiasing:true
        anchors.fill:parent;visible:!root.gpu || !root.compiled
        gradient:Gradient{
            GradientStop{position:0;color:root.localColors.ceramicEdge}
            GradientStop{position:.26;color:root.localColors.ground}
            GradientStop{position:.76;color:root.localColors.ground}
            GradientStop{position:1;color:root.localColors.mist}
        }
    }
    Loader{
        id:waterLoader;anchors.fill:parent
        active:root.gpuAvailable
        sourceComponent:Component{
    ShaderEffect{
        id:water;objectName:"liquidShader";anchors.fill:parent
        visible:root.gpu && root.displayed>=0
        // Limit fragment cost on high-DPI monitors without scaling text or controls.
        readonly property real screenScale:Math.max(1,Screen.devicePixelRatio)
        readonly property real ratio:Theme.textureScale(width,height,screenScale,390000)
        layer.enabled:root.gpu && root.visible && root.host && root.host.visible && root.displayed>=5 && ratio<screenScale
        layer.textureSize:Qt.size(Math.max(1,Math.round(width*ratio)),Math.max(1,Math.round(height*ratio)))
        layer.smooth:true
        opacity:Math.pow(Math.abs(2*root.fade-1),.65)
        property real effect:Math.max(0,root.displayed)
        property vector4d tail:Qt.vector4d(root.trailPoint.x,root.trailPoint.y,root.trailLife,0)
        property real impact:root.impactX
        property real beat:Math.sin(Math.PI*Math.pow(1-root.hitLife,.52))
        property real phase:root.time
        property real aspect:width/Math.max(1,height)
        property real strength:root.level
        property real night:root.nightMode?1:0
        property real spread:1-Math.pow(1-root.mixTime,3)
        property real pulse:Math.sin(Math.PI*root.surge)
        property real ripple:root.ring
        property vector2d pointer:Qt.vector2d(root.sampled.x,root.sampled.y)
        property vector2d origin:Qt.vector2d(root.center.x,root.center.y)
        property color porcelain:root.localColors.porcelain
        property color cobalt:root.localColors.cobalt
        property color lapis:root.localColors.lapis
        property color gold:root.localColors.gold
        property color jade:root.localColors.jade
        property color clay:root.localColors.clay
        fragmentShader:backend.tools.liquidShader
    }
        }
    }
}
