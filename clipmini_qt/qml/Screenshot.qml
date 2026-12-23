import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Dialogs as Dialogs

Window {
    id:shot
    objectName:"screenshotWindow"
    title:"轻延 · 截图"
    transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint
    color:"black"
    property string source:""
    property real pixelX:1
    property real pixelY:1
    property string rendered:""
    property string tool:"select"
    property string ink:"#ff453a"
    property var marks:[]
    property var draft:null
    property string status:""
    property point first:Qt.point(0,0)
    property point last:Qt.point(0,0)
    readonly property real sx:Math.min(first.x,last.x)
    readonly property real sy:Math.min(first.y,last.y)
    readonly property real sw:Math.abs(first.x-last.x)
    readonly property real sh:Math.abs(first.y-last.y)
    property bool selected:false
    readonly property var box:[sx,sy,sw,sh]
    function begin(){
        if(visible || backend.desktopPins.dragging)return
        backend.desktopPins.endCapture()
        let a=backend.desktopPins.beginCapture()
        if(!a.source)return
        source=a.source;x=a.x;y=a.y;width=a.w;height=a.h;pixelX=a.pw/a.w;pixelY=a.ph/a.h
        reset()
        show();raise();requestActivate()
    }
    function reset(){
        first=last=Qt.point(0,0);selected=false
        marks=[];draft=null;rendered="";tool="select";status=""
    }
    function cancel(){
        hide();reset();source=""
        backend.desktopPins.endCapture()
    }
    function refresh(){
        rendered=marks.length?backend.desktopPins.preview(box,marks):""
        if(marks.length && !rendered)status="标注预览失败"
    }
    function finish(action,path=""){
        if(!selected)return
        status=""
        if(backend.desktopPins.finish(box,marks,action,path))cancel()
        else if(!status)status="操作未完成，请重试"
    }
    Shortcut{sequence:"Escape";onActivated:shot.cancel()}
    Shortcut{sequence:"Return";enabled:shot.tool!=="text";onActivated:shot.finish("copy")}
    Shortcut{sequence:"Ctrl+Z";onActivated:if(shot.marks.length){shot.marks=shot.marks.slice(0,-1);shot.refresh()}}
    onClosing:e=>{e.accepted=false;cancel()}
    Connections{target:backend.desktopPins;function onMessage(value){if(shot.visible)shot.status=value}}
    Dialogs.FileDialog{
        id:save
        fileMode:Dialogs.FileDialog.SaveFile;defaultSuffix:"png";nameFilters:["PNG 图片 (*.png)"]
        onAccepted:shot.finish("save",selectedFile)
    }
    Image{anchors.fill:parent;source:shot.source;cache:false;fillMode:Image.Stretch}
    Rectangle{width:parent.width;height:shot.sy;color:"#77081729"}
    Rectangle{x:0;y:shot.sy;width:shot.sx;height:shot.sh;color:"#77081729"}
    Rectangle{x:shot.sx+shot.sw;y:shot.sy;width:Math.max(0,parent.width-x);height:shot.sh;color:"#77081729"}
    Rectangle{y:shot.sy+shot.sh;width:parent.width;height:Math.max(0,parent.height-y);color:"#77081729"}
    Item{
        id:selection;x:shot.sx;y:shot.sy;width:shot.sw;height:shot.sh;clip:true
        Image{anchors.fill:parent;source:shot.rendered;visible:!!shot.rendered;cache:false;fillMode:Image.Stretch}
        Canvas{
            id:stroke;anchors.fill:parent
            property var drawing:shot.draft
            onDrawingChanged:requestPaint()
            onPaint:{
                let ctx=getContext("2d");ctx.reset()
                let m=drawing
                if(!m)return
                let a=m.x1,b=m.y1,c=m.x2,d=m.y2
                ctx.strokeStyle=m.tool==="mosaic"?"#e9eef5":m.color
                ctx.lineWidth=3;ctx.lineCap="round";ctx.lineJoin="round"
                if(m.tool==="rect" || m.tool==="mosaic")ctx.strokeRect(a,b,c-a,d-b)
                else if(m.tool==="ellipse"){
                    ctx.beginPath();ctx.ellipse(Math.min(a,c),Math.min(b,d),Math.abs(c-a),Math.abs(d-b));ctx.stroke()
                }else if(m.tool==="pen"){
                    let points=m.points||[]
                    if(points.length){ctx.beginPath();ctx.moveTo(points[0][0],points[0][1]);for(let i=1;i<points.length;i++)ctx.lineTo(points[i][0],points[i][1]);ctx.stroke()}
                }else if(m.tool==="arrow"){
                    ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(c,d)
                    let dx=c-a,dy=d-b,u=Math.min(.4,12/Math.max(1,Math.hypot(dx,dy)))
                    for(let k of [-.6,.6]){ctx.moveTo(c,d);ctx.lineTo(c-(dx-k*dy)*u,d-(dy+k*dx)*u)}
                    ctx.stroke()
                }
            }
        }
    }
    Rectangle{
        x:shot.sx;y:shot.sy;width:shot.sw;height:shot.sh
        visible:width>0 && height>0;color:"transparent";border.color:"#66bfff";border.width:2
        Repeater{
            model:[Qt.point(0,0),Qt.point(1,0),Qt.point(0,1),Qt.point(1,1)]
            Rectangle{
                required property point modelData
                visible:shot.selected && shot.tool==="select" && !shot.marks.length
                x:modelData.x*(parent.width-width);y:modelData.y*(parent.height-height)
                width:7;height:7;radius:2;color:"#ffffff";border.color:"#388be5"
            }
        }
    }
    Label{
        visible:!shot.selected
        anchors.horizontalCenter:parent.horizontalCenter;y:20
        color:"white";padding:10;text:"拖动框选截图区域  ·  Esc 取消"
        background:Rectangle{radius:12;color:"#e71c2b3b"}
    }
    Label{
        visible:shot.sw>2 && shot.sh>2
        x:shot.sx;y:Math.max(2,shot.sy-height-3);padding:4
        text:Math.round(shot.sw*shot.pixelX)+" × "+Math.round(shot.sh*shot.pixelY)
        color:"white";background:Rectangle{radius:5;color:"#e71c2b3b"}
    }
    MouseArea{
        id:selector;objectName:"screenshotSelector"
        anchors.fill:parent
        cursorShape:shot.tool==="select"&&shot.selected?Qt.SizeAllCursor:Qt.CrossCursor
        acceptedButtons:Qt.LeftButton|Qt.RightButton
        property string gesture:""
        property point origin
        property var oldBox:[]
        function px(x){return Math.max(0,Math.min(width,x))}
        function py(y){return Math.max(0,Math.min(height,y))}
        function inside(x,y){return x>=shot.sx && y>=shot.sy && x<=shot.sx+shot.sw && y<=shot.sy+shot.sh}
        onPressed:e=>{
            if(e.button===Qt.RightButton){shot.cancel();return}
            gesture="";origin=Qt.point(e.x,e.y);oldBox=shot.box
            if(shot.selected && shot.tool!=="select"){
                if(!inside(e.x,e.y) || shot.marks.length>=100)return
                let x=e.x-shot.sx,y=e.y-shot.sy
                if(shot.tool==="text"){
                    if(textMark.text.trim()){
                        shot.marks=shot.marks.concat([{tool:"text",x1:x,y1:y,x2:x,y2:y,color:shot.ink,text:textMark.text}])
                        shot.refresh()
                    }
                    return
                }
                gesture="mark"
                shot.draft={tool:shot.tool,x1:x,y1:y,x2:x,y2:y,color:shot.ink,points:[[x,y]]}
                return
            }
            if(shot.selected && shot.marks.length)return
            if(shot.selected && inside(e.x,e.y)){
                let nearL=e.x-shot.sx<12,nearR=shot.sx+shot.sw-e.x<12
                let nearT=e.y-shot.sy<12,nearB=shot.sy+shot.sh-e.y<12
                if((nearL||nearR)&&(nearT||nearB)){
                    gesture="resize"
                    shot.first=Qt.point(nearL?shot.sx+shot.sw:shot.sx,nearT?shot.sy+shot.sh:shot.sy)
                    shot.last=Qt.point(e.x,e.y)
                }else gesture="move"
                shot.selected=false
            }else{
                gesture="select";shot.selected=false;shot.rendered="";shot.marks=[]
                shot.first=shot.last=Qt.point(e.x,e.y)
            }
        }
        onPositionChanged:e=>{
            if(!pressed)return
            if(gesture==="select" || gesture==="resize")shot.last=Qt.point(px(e.x),py(e.y))
            else if(gesture==="move"){
                let x=Math.max(0,Math.min(width-oldBox[2],oldBox[0]+e.x-origin.x))
                let y=Math.max(0,Math.min(height-oldBox[3],oldBox[1]+e.y-origin.y))
                shot.first=Qt.point(x,y);shot.last=Qt.point(x+oldBox[2],y+oldBox[3])
            }else if(gesture==="mark" && shot.draft){
                let x=Math.max(0,Math.min(shot.sw,e.x-shot.sx)),y=Math.max(0,Math.min(shot.sh,e.y-shot.sy))
                let d=shot.draft
                shot.draft=Object.assign({},d,{x2:x,y2:y,points:d.tool==="pen" && d.points.length<4096?d.points.concat([[x,y]]):d.points})
            }
        }
        onReleased:{
            if(gesture==="mark"){
                let d=shot.draft;shot.draft=null
                if(d && (d.tool==="pen"?d.points.length>1:Math.hypot(d.x2-d.x1,d.y2-d.y1)>3)){
                    shot.marks=shot.marks.concat([d]);shot.refresh()
                }
            }else if(gesture)shot.selected=shot.sw>=5 && shot.sh>=5
            gesture=""
        }
        onCanceled:{shot.draft=null;gesture="";shot.selected=shot.sw>=5 && shot.sh>=5}
    }
    Rectangle{
        id:toolbar
        visible:shot.selected
        width:Math.min(610,shot.width-12)
        height:layout.implicitHeight+16
        x:Math.max(6,Math.min(shot.width-width-6,shot.sx+shot.sw-width))
        y:Math.max(6,Math.min(shot.height-height-6,shot.sy+shot.sh+height+6<=shot.height?shot.sy+shot.sh+6:shot.sy-height-6))
        radius:13;antialiasing:true;color:Theme.sheet;border.color:Theme.stroke
        MouseArea{anchors.fill:parent}
        ColumnLayout{
            id:layout
            anchors.fill:parent;anchors.margins:8;spacing:4
            Flow{
                Layout.fillWidth:true;spacing:4
                Repeater{
                    model:[["select","选区"],["rect","矩形"],["ellipse","圆形"],["arrow","箭头"],["pen","画笔"],["mosaic","马赛克"],["text","文字"]]
                    GlassButton{
                        required property var modelData
                        text:modelData[1];accent:shot.tool===modelData[0]
                        onClicked:shot.tool=modelData[0]
                    }
                }
                GlassButton{text:"撤回";enabled:shot.marks.length>0;onClicked:{shot.marks=shot.marks.slice(0,-1);shot.refresh()}}
            }
            RowLayout{
                Layout.fillWidth:true
                Repeater{
                    model:["#ff453a","#ffcc00","#0a84ff","#34c759","#ffffff","#222222"]
                    Rectangle{
                        required property string modelData
                        width:19;height:19;radius:9.5;color:modelData
                        border.width:shot.ink===modelData?3:1;border.color:Theme.stroke
                        TapHandler{onTapped:shot.ink=modelData}
                    }
                }
                GlassField{id:textMark;Layout.fillWidth:true;visible:shot.tool==="text";placeholderText:"输入文字，再点击选区";maximumLength:500}
                Item{Layout.fillWidth:true;visible:shot.tool!=="text"}
                Label{text:shot.marks.length+"/100";color:Theme.secondary;font.pixelSize:11}
            }
            Label{visible:!!shot.status;text:shot.status;color:Theme.warning;wrapMode:Text.Wrap;Layout.fillWidth:true}
            Flow{
                Layout.fillWidth:true;spacing:4
                GlassButton{text:"重新框选";onClicked:shot.reset()}
                GlassButton{objectName:"screenshotPin";text:"钉到桌面";onClicked:shot.finish("pin")}
                GlassButton{text:"保存";onClicked:save.open()}
                GlassButton{text:"取消";onClicked:shot.cancel()}
                GlassButton{objectName:"screenshotCopy";text:"完成 · 复制";accent:true;onClicked:shot.finish("copy")}
            }
        }
    }
}
