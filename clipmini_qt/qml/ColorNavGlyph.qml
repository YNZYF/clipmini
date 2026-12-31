import QtQuick
import QtQuick.Shapes

// One small, retained vector scene per navigation item. Motion changes item
// one finite semantic gesture, never the row's geometry or a per-frame Canvas repaint.
// Hover is a single 640ms play, then perfectly still; no breathing loop.
Item {
    id: icon
    objectName: "navColor-" + kind
    property string kind:"note"
    property bool engaged:false
    property bool motionAllowed:Theme.motion&&visible
    property real phase:1
    readonly property bool animating:drawIn.running
    readonly property var swatches:({
       note:["#f9d6b6","#e88b42","#a84b27","#fff9ed"],
       check:["#c7f4e1","#50bd93","#187f63","#ffffff"],
       clip:["#d4e4ff","#6993e8","#3148ab","#fcfdff"],
       review:["#e9ddff","#9673df","#5b3ba8","#fffaff"],
       search:["#c7f2f5","#52c0ce","#147683","#f4ffff"],
       idea:["#fff1be","#f1bc4d","#ad6b14","#fffaf0"],
       memo:["#ffe0e2","#ee8296","#ae4d70","#fff9f9"],
       history:["#d9e0ff","#8492e0","#4657a7","#f9fbff"],
       convert:["#e1eafd","#74a5f0","#416dc3","#fffaff"]
    })[kind]||["#dce7fa","#88a6d8","#496da7","#ffffff"]
    readonly property color pale:swatches[0]
    readonly property color vivid:swatches[1]
    readonly property color ink:swatches[2]
    readonly property color paper:swatches[3]
    width:24;height:24
    function part(a,b){return Math.max(0,Math.min(1,(phase-a)/b))}
    function play(){
        drawIn.stop()
        if(!motionAllowed){phase=1;return}
        phase=0;drawIn.start()
    }
    function reset(){
        drawIn.stop();phase=1
    }
    onEngagedChanged:{
        if(engaged&&motionAllowed)play()
        else reset()
    }
    onMotionAllowedChanged:{
        if(!motionAllowed)reset()
        else if(engaged)play()
    }
    onVisibleChanged:if(!visible)reset()
    NumberAnimation{id:drawIn;target:icon;property:"phase";from:0;to:1;duration:640;easing.type:Easing.Linear}
    // Static vector shapes preserve crisp edges at any screen scaling.
    component Mark:Shape {
        id:mark
        property string d:""
        property color stroke:icon.ink
        property color fill:"transparent"
        property real sw:1.65
        width:24;height:24
        ShapePath{strokeColor:mark.stroke;fillColor:mark.fill;strokeWidth:mark.sw
            capStyle:ShapePath.RoundCap;joinStyle:ShapePath.RoundJoin
            PathSvg{path:mark.d}
        }
    }
    component InkLine:Rectangle {
        property int step:0
        property real full:9
        width:full*icon.part(.08+step*.18,.30);height:1.4;radius:.7
        color:icon.ink
        opacity:icon.part(.02+step*.18,.14)
    }
    Item{
        id:art;width:24;height:24;anchors.centerIn:parent
        scale:Math.min(icon.width,icon.height)/24
        Rectangle {
            anchors.fill:parent;radius:7;antialiasing:true
            gradient:Gradient{
                GradientStop{position:0;color:icon.pale}
                GradientStop{position:1;color:Qt.tint(icon.pale,Qt.rgba(icon.vivid.r,icon.vivid.g,icon.vivid.b,.58))}
            }
            border.width:1;border.color:Qt.rgba(icon.ink.r,icon.ink.g,icon.ink.b,Theme.dark?.40:.20)
        }
        Rectangle{x:1.1;y:1.1;width:21.8;height:21.8;radius:6;color:"transparent";border.color:"#80ffffff";border.width:.7;opacity:.8}
        Loader{
            anchors.fill:parent
            sourceComponent:({note:noteDrawing,check:checkDrawing,clip:clipDrawing,review:reviewDrawing,
                search:searchDrawing,idea:ideaDrawing,memo:memoDrawing,history:historyDrawing,convert:convertDrawing})[icon.kind]||noteDrawing
        }
    }
    Component{id:noteDrawing;Item{
        Mark{d:"M6 4 H15 Q17 4 17 6 V19 H6 Q4.7 19 4.7 17.7 V6 Q4.7 4 6 4 Z";fill:icon.paper;sw:1.25}
        Mark{d:"M8 4 V19";sw:1.2}
        InkLine{x:10;y:8;step:0;full:4.5}
        InkLine{x:10;y:11.2;step:1;full:4}
        Item{x:13;y:11;rotation:-25+10*Math.sin(icon.phase*Math.PI);width:5;height:11
            Rectangle{anchors.centerIn:parent;width:3.2;height:9;radius:1.1;color:"#f4ae56";border.color:"#a25529";border.width:.8}
            Rectangle{x:1;y:8.5;width:3;height:2;rotation:45;radius:.5;color:"#a25529"}
        }
    }}
    Component{id:checkDrawing;Item{
        Rectangle{x:4;y:4;width:16;height:16;radius:8;color:icon.paper;border.width:1.2;border.color:icon.ink}
        Item{x:6;y:6;width:12*icon.part(.10,.65);height:12;clip:true
            Mark{x:-6;y:-6;d:"M7.5 12.2 L10.7 15.4 L16.5 8.8";stroke:icon.ink;sw:2.05}
        }
        Rectangle{x:16.8;y:4.5;width:3.2;height:3.2;radius:1.6;color:"#f3b84c";scale:icon.part(.58,.40)}
    }}
    Component{id:clipDrawing;Item{
        Mark{d:"M7 5 H17 Q18 5 18 6.6 V20 H6 Q5 20 5 18.8 V6.6 Q5 5 7 5 Z";stroke:icon.ink;fill:icon.paper;sw:1.3}
        Rectangle{x:8;y:3;width:8;height:4.6;radius:2;color:"#8eabfb";border.color:icon.ink;border.width:1.1}
        InkLine{x:8;y:9.2;step:0;full:7.5}
        InkLine{x:8;y:12.6;step:1;full:7.5}
        InkLine{x:8;y:16;step:2;full:5.4}
    }}
    Component{id:reviewDrawing;Item{
        Rectangle{x:4.3;y:5.5;width:15.4;height:14.7;radius:3;color:icon.paper;border.color:icon.ink;border.width:1.2}
        Rectangle{x:5.3;y:6.5;width:13.4;height:4;radius:1.4;color:icon.vivid}
        Mark{d:"M8 4 V7 M16 4 V7";sw:1.7}
        Text{x:7.8;y:10.9;text:"今";font.pixelSize:9;font.bold:true;color:icon.ink;scale:.65+.35*icon.part(.15,.55)}
        Item{x:16.5;y:12;width:6;height:6;scale:.5+.5*icon.part(.4,.55);rotation:25*(1-icon.phase)
            Mark{x:-17;y:-12;d:"M19.7 12 L20.65 14.1 L22.7 15 L20.65 15.9 L19.7 18 L18.8 15.9 L16.7 15 L18.8 14.1 Z";stroke:"#bf841d";fill:"#ffda72";sw:.65}
        }
    }}
    Component{id:searchDrawing;Item{
        Item{x:0;y:0;width:24;height:24;rotation:-9*Math.sin(icon.phase*Math.PI)
            Rectangle{x:5.1;y:4.4;width:11.4;height:11.4;radius:5.7;color:icon.paper;border.color:icon.ink;border.width:1.7}
            Mark{d:"M14.8 14.2 L19.4 19.3";stroke:icon.ink;sw:2.2}
            Rectangle{x:7.7;y:6.5+4.5*icon.phase;width:6.3;height:1.6;radius:.8;color:"#57c9c7";opacity:.4+.45*Math.sin(icon.phase*Math.PI)}
        }
    }}
    Component{id:ideaDrawing;Item{
        Item{x:0;y:0;width:24;height:24;scale:.85+.15*icon.part(.07,.5)
            Mark{d:"M8.3 17 L8.3 15.6 C4.6 12.1 6.4 5.7 12 5.7 C17.6 5.7 19.4 12.1 15.7 15.6 V17 Z";stroke:icon.ink;fill:"#fff8cf";sw:1.5}
            Mark{d:"M9.1 19 H14.9 M10.1 21 H13.9";stroke:icon.ink;sw:1.6}
        }
        Mark{d:"M12 2.9 V4.1 M4.2 5.2 L5.5 6.5 M19.8 5.2 L18.5 6.5 M2.5 12 H4 M20 12 H21.5";stroke:"#c57b17";sw:1.15;opacity:.15+.85*icon.part(.30,.55)}
    }}
    Component{id:memoDrawing;Item{
        Rectangle{x:5.4;y:6;width:13.4;height:14;radius:2.6;color:"#eeb3c5";border.color:icon.ink;border.width:1.05;rotation:-10}
        Item{x:7;y:4;width:13;height:16;rotation:-11*Math.sin(icon.phase*Math.PI)
            Rectangle{anchors.fill:parent;radius:2.2;color:icon.paper;border.color:icon.ink;border.width:1.2}
            Rectangle{x:1.2;y:1.3;width:10.6;height:3;radius:1;color:"#f2a5b6"}
            InkLine{x:3;y:7;step:0;full:7}
            InkLine{x:3;y:10.2;step:1;full:6.2}
            InkLine{x:3;y:13.2;step:2;full:4.8}
        }
    }}
    Component{id:historyDrawing;Item{
        Rectangle{x:6.1;y:4.8;width:14;height:14;radius:7;color:icon.paper;border.color:icon.ink;border.width:1.4}
        Item{width:24;height:24;rotation:-360*(1-icon.phase)
            Mark{d:"M13.1 11.6 V7.7 M13.1 11.6 L16.5 13.5";sw:1.6}
        }
        Mark{d:"M11.5 4.9 C6.5 4.8 3.5 8 3.5 12 H6.2 M3.5 12 L2.5 8.9 M3.5 12 L6.9 10.6";stroke:"#7061cf";sw:1.55}
        Rectangle{x:16.4;y:15.6;width:4.3;height:4.3;radius:2.15;color:"#f2ce69";border.color:"#be9133";border.width:.6}
    }}
    Component{id:convertDrawing;Item{
        Mark{x:2.1*Math.sin(icon.phase*Math.PI);d:"M5 7.6 H18 M14.1 4 L18 7.6 L14.1 11.2";stroke:"#305db9";sw:2}
        Mark{x:-2.1*Math.sin(icon.phase*Math.PI);d:"M19 16.3 H6 M9.9 12.7 L6 16.3 L9.9 19.9";stroke:"#ab5bbf";sw:2}
        Rectangle{x:3.4;y:6.3;width:2.8;height:2.8;radius:1.4;color:"#6ca6ef"}
        Rectangle{x:17.5;y:14.9;width:2.8;height:2.8;radius:1.4;color:"#d993dd"}
    }}
}
