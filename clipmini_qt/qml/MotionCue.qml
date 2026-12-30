import QtQuick
import QtQuick.Window
Item{
    id:cue
    property string mode:"spark"
    property real radius:12
    property color ink:Theme.accent
    property point hotspot:Qt.point(width/2,height/2)
    property real phase:0
    readonly property real bleed:mode==="spark"?28:6
    signal ended()
    function play(){run.stop();phase=0;if(Theme.motion)run.start();else ended()}
    NumberAnimation{id:run;target:cue;property:"phase";from:0;to:1;duration:cue.mode==="shine"?980:520;easing.type:Easing.Linear;onFinished:cue.ended()}
    readonly property real spanW:Math.max(1,width-1)
    readonly property real spanH:Math.max(1,height-1)
    readonly property real cornerR:Math.max(.1,Math.min(radius,spanW/2,spanH/2))
    readonly property real straightW:spanW-2*cornerR
    readonly property real straightH:spanH-2*cornerR
    readonly property real quarterArc:Math.PI*cornerR/2
    readonly property real perimeter:2*(spanW+spanH-4*cornerR)+2*Math.PI*cornerR
    function pointAt(v){
        let d=((v%perimeter)+perimeter)%perimeter
        const x=.5,y=.5
        if(d<straightW)return Qt.point(x+cornerR+d,y)
        d-=straightW;if(d<quarterArc){let a=-Math.PI/2+d/cornerR;return Qt.point(x+spanW-cornerR+cornerR*Math.cos(a),y+cornerR+cornerR*Math.sin(a))}
        d-=quarterArc;if(d<straightH)return Qt.point(x+spanW,y+cornerR+d)
        d-=straightH;if(d<quarterArc){let a=d/cornerR;return Qt.point(x+spanW-cornerR+cornerR*Math.cos(a),y+spanH-cornerR+cornerR*Math.sin(a))}
        d-=quarterArc;if(d<straightW)return Qt.point(x+spanW-cornerR-d,y+spanH)
        d-=straightW;if(d<quarterArc){let a=Math.PI/2+d/cornerR;return Qt.point(x+cornerR+cornerR*Math.cos(a),y+spanH-cornerR+cornerR*Math.sin(a))}
        d-=quarterArc;if(d<straightH)return Qt.point(x,y+spanH-cornerR-d)
        d-=straightH;let b=Math.PI+d/cornerR;return Qt.point(x+cornerR+cornerR*Math.cos(b),y+cornerR+cornerR*Math.sin(b))
    }
    // GPU path consumes one phase uniform per rendered frame, not forty
    // per-segment JavaScript geometry bindings or an uploaded Canvas texture.
    // Retained equivalent rounded stroke geometry remains for software/error.
    Item{
        objectName:cue.mode==="spark"?"clickSparkCanvas":"shineBeamCanvas"
        anchors.fill:parent
        Loader{
            id:native;anchors.fill:parent;anchors.margins:-cue.bleed
            active:GraphicsInfo.api!==GraphicsInfo.Software
            sourceComponent:Component{
                ShaderEffect{
                    objectName:cue.mode==="spark"?"nativeSparkShader":"nativeShineShader"
                    readonly property bool compiled:status===ShaderEffect.Compiled
                    readonly property bool gpuPath:status!==ShaderEffect.Error&&fragmentShader.toString()!==""
                    property real phasePos:cue.phase
                    property real kind:cue.mode==="spark"?0:1
                    property real cornerSize:cue.radius
                    property real bleedSize:cue.bleed
                    property vector2d span:Qt.vector2d(cue.width,cue.height)
                    property vector2d clickOrigin:Qt.vector2d(cue.hotspot.x,cue.hotspot.y)
                    property color accentColor:Theme.accent
                    property color shineColor:cue.ink
                    fragmentShader:backend.tools.cueShader
                }
            }
        }
        Loader{
            objectName:cue.mode+"CueFallback"
            anchors.fill:parent
            active:!native.active||!!native.item&&native.item.status===ShaderEffect.Error
            sourceComponent:Component{
            Item{
        Repeater{
            model:cue.mode==="spark"?10:20
            delegate:Item{
                id:beam;required property int index
                readonly property bool spark:cue.mode==="spark"
                readonly property real angle:index*2*Math.PI/10-.08
                readonly property real start:5+Math.sqrt(cue.phase)*32
                readonly property real finish:start+3+9*(1-cue.phase)
                readonly property real cx:Math.max(0,Math.min(cue.width,cue.hotspot.x))
                readonly property real cy:Math.max(0,Math.min(cue.height,cue.hotspot.y))
                readonly property point a:spark?Qt.point(cx+Math.cos(angle)*start,cy+Math.sin(angle)*start):cue.pointAt((cue.phase-index*.009)*cue.perimeter)
                readonly property point b:spark?Qt.point(cx+Math.cos(angle)*finish,cy+Math.sin(angle)*finish):cue.pointAt((cue.phase-(index+1)*.009)*cue.perimeter)
                readonly property real alpha:spark?Math.pow(1-cue.phase,.9):Math.pow(1-index/20,1.65)
                readonly property real outerWidth:spark?4.2-1.5*cue.phase:3.2+alpha*4
                readonly property real innerWidth:spark?1.6:1.5+alpha*2.7
                width:Math.hypot(b.x-a.x,b.y-a.y);height:0
                x:(a.x+b.x-width)/2;y:(a.y+b.y)/2
                rotation:Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI
                Rectangle{
                    anchors.centerIn:parent;width:beam.width+height;height:beam.outerWidth;radius:height/2;antialiasing:true
                    color:Qt.rgba(Theme.accent.r,Theme.accent.g,Theme.accent.b,beam.alpha*(beam.spark?.92:.30))
                }
                Rectangle{
                    anchors.centerIn:parent;width:beam.width+height;height:beam.innerWidth;radius:height/2;antialiasing:true
                    color:beam.spark?Qt.rgba(1,1,1,beam.alpha*.82):Qt.rgba(cue.ink.r,cue.ink.g,cue.ink.b,beam.alpha*.98)
                }
            }
        }
            }
            }
        }
    }
}
