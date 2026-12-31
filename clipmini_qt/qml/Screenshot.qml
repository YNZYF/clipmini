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
    color:"transparent"
    signal analyze(int mode)
    property int fontSize:18
    property bool typing:false
    property bool warming:false
    property bool moved:false
    function commit(){
        if(!typing)return
        typing=false
        if(textMark.text.trim() && marks.length<100){
            marks=marks.concat([{tool:"text",x1:textMark.x-sx,y1:textMark.y-sy,x2:0,y2:0,color:ink,size:fontSize,text:textMark.text.slice(0,500)}])
            refresh()
        }
        textMark.clear()
    }
    onFrameSwapped:if(warming && frozen.status===Image.Ready){warming=false;opacity=1;requestActivate()}
    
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
        opacity=0;warming=true;show();raise();fallback.restart()
    }
    Timer{id:fallback;interval:160;onTriggered:if(shot.warming){shot.warming=false;shot.opacity=1;shot.requestActivate()}}
    function reset(){
        typing=false;textMark.clear();moved=false;first=last=Qt.point(0,0);selected=false
        marks=[];draft=null;rendered="";tool="select";status=""
    }
    function cancel(){
        warming=false;hide();reset();source=""
        backend.desktopPins.endCapture()
    }
    function refresh(){
        rendered=marks.length?backend.desktopPins.preview(box,marks):""
        if(marks.length && !rendered)status="标注预览失败"
    }
    function finish(action,path=""){
        if(!selected)return
        status=""
        commit()
        if(backend.desktopPins.finish(box,marks,action,path)){
            cancel()
            if(action==="ocr"||action==="ai")shot.analyze(action==="ocr"?11:10)
        }
        else if(!status)status="操作未完成，请重试"
    }
    Shortcut{sequence:"Escape";enabled:!shot.typing;onActivated:shot.cancel()}
    Shortcut{sequence:"Return";enabled:shot.tool!=="text";onActivated:shot.finish("copy")}
    Shortcut{sequence:"Ctrl+Z";enabled:!shot.typing;onActivated:if(shot.marks.length){shot.marks=shot.marks.slice(0,-1);shot.refresh()}}
    onClosing:e=>{e.accepted=false;cancel()}
    Connections{target:backend.desktopPins;function onMessage(value){if(shot.visible)shot.status=value}}
    Dialogs.FileDialog{
        id:save
        fileMode:Dialogs.FileDialog.SaveFile;defaultSuffix:"png";nameFilters:["PNG 图片 (*.png)"]
        onAccepted:shot.finish("save",selectedFile)
    }
    Image{id:frozen;anchors.fill:parent;source:shot.source;cache:false;fillMode:Image.Stretch}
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
            shot.commit();gesture="";origin=Qt.point(e.x,e.y);oldBox=shot.box
            if(shot.selected && shot.tool!=="select"){
                if(!inside(e.x,e.y) || shot.marks.length>=100)return
                let x=e.x-shot.sx,y=e.y-shot.sy
                if(shot.tool==="text"){
                    textMark.x=Math.min(e.x,Math.max(shot.sx,shot.sx+shot.sw-32))
                    textMark.y=Math.min(e.y,Math.max(shot.sy,shot.sy+shot.sh-shot.fontSize-6))
                    shot.typing=true;textMark.forceActiveFocus()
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
    TextArea{
        id:textMark;objectName:"inlineCaption";visible:shot.typing
        width:Math.max(20,Math.min(shot.sx+shot.sw-x,Math.max(90,contentWidth+12)))
        height:Math.min(shot.sy+shot.sh-y,contentHeight+6);clip:true
        padding:0;font.pixelSize:shot.fontSize;font.bold:true;color:shot.ink;selectByMouse:true
        textFormat:TextEdit.PlainText;wrapMode:TextEdit.NoWrap
        background:Rectangle{color:"#24374b62";border.color:"#81c6ff";radius:3}
        Keys.priority:Keys.BeforeItem
        Keys.onPressed:e=>{
            if(inputMethodComposing)return
            if(e.key===Qt.Key_Escape){shot.typing=false;clear();e.accepted=true}
            else if((e.key===Qt.Key_Return||e.key===Qt.Key_Enter)&&!(e.modifiers&Qt.ShiftModifier)){shot.commit();e.accepted=true}
        }
        onTextChanged:if(length>500)remove(500,length)
    }
    component ToolKey:GlassButton{
        quiet:!accent;implicitHeight:32;leftPadding:hasBadge?(quiet?25:28):8;rightPadding:5;font.pixelSize:13
    }
    Rectangle{
        id:toolbar;objectName:"captureTools";visible:shot.selected
        property real mx:0
        property real my:0
        width:Math.min(612,shot.width-12);height:layout.implicitHeight+14
        x:Math.max(6,Math.min(shot.width-width-6,shot.moved?mx:shot.sx+shot.sw-width))
        y:Math.max(6,Math.min(shot.height-height-6,shot.moved?my:shot.sy+shot.sh+height+8<=shot.height?shot.sy+shot.sh+8:shot.sy-height-8))
        radius:16;color:Theme.sheet;border.color:Theme.outline
        MouseArea{anchors.fill:parent}
        ColumnLayout{
            id:layout;anchors.fill:parent;anchors.margins:7;spacing:3
            Flow{
                Layout.fillWidth:true;spacing:3
                Rectangle{
                    width:34;height:32;radius:9;color:Theme.field
                    ActionBadge{anchors.centerIn:parent;kind:"grip";width:20;height:20}
                    MouseArea{
                        anchors.fill:parent;cursorShape:Qt.SizeAllCursor
                        property point grab
                        onPressed:e=>{grab=Qt.point(e.x,e.y);toolbar.mx=toolbar.x;toolbar.my=toolbar.y;shot.moved=true}
                        onPositionChanged:e=>{if(pressed){toolbar.mx=toolbar.x+e.x-grab.x;toolbar.my=toolbar.y+e.y-grab.y}}
                    }
                }
                Repeater{
                    model:[["select","选区"],["rect","矩形"],["ellipse","圆形"],["arrow","箭头"],["pen","画笔"],["mosaic","马赛克"],["text","文字"]]
                    ToolKey{required property var modelData;text:modelData[1];accent:shot.tool===modelData[0];onClicked:{shot.commit();shot.tool=modelData[0]}}
                }
                ToolKey{text:"撤回";enabled:shot.typing||shot.marks.length>0;onClicked:{shot.commit();shot.marks=shot.marks.slice(0,-1);shot.refresh()}}
                ToolKey{text:"重选";onClicked:shot.reset()}
            }
            RowLayout{
                visible:["rect","ellipse","arrow","pen","text"].includes(shot.tool);spacing:8
                Repeater{
                    model:["#ff453a","#ffcc00","#0a84ff","#34c759","#ffffff","#222222"]
                    Rectangle{required property string modelData;implicitWidth:20;implicitHeight:20;radius:10;color:modelData
                        border.width:shot.ink===modelData?3:1;border.color:shot.ink===modelData?Theme.ring:Theme.outline
                        TapHandler{onTapped:shot.ink=modelData}}
                }
                GlassChoice{visible:shot.tool==="text";model:["14","18","24","32","42"];currentIndex:1;Layout.preferredWidth:72;onActivated:shot.fontSize=Number(currentText)}
                Label{visible:shot.tool==="text";text:"点击选区输入 · 回车确认 · Shift+回车换行";color:Theme.secondary;font.pixelSize:12;Layout.fillWidth:true;elide:Text.ElideRight}
            }
            Rectangle{Layout.fillWidth:true;implicitHeight:1;color:Theme.divider}
            Flow{
                Layout.fillWidth:true;spacing:5
                ToolKey{text:"提取文字";onClicked:shot.finish("ocr")}
                ToolKey{text:"AI 识图";onClicked:shot.finish("ai")}
                ToolKey{objectName:"screenshotPin";text:"钉到桌面";onClicked:shot.finish("pin")}
                ToolKey{text:"保存";onClicked:{shot.commit();save.open()}}
                ToolKey{text:"取消";onClicked:shot.cancel()}
                ToolKey{objectName:"screenshotCopy";text:"完成 · 复制";accent:true;onClicked:shot.finish("copy")}
            }
            Label{visible:!!shot.status;text:shot.status;color:Theme.warning;wrapMode:Text.Wrap;Layout.fillWidth:true}
        }
    }
}
