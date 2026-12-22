import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Dialogs

Popup{
    id:panel
    objectName:"pictureTools"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true;padding:15
    width:Math.min(1080,parent.width-26);height:Math.min(780,parent.height-26)
    background:SheetSurface{}
    property var entry:({})
    property var steps:[]
    property string ink:"#ff453a"
    property string status:""
    function begin(row){entry=row;steps=[];status="";mode.currentIndex=0;open()}
    function output(path){
        status=entry.uid?backend.tools.editMemory(entry.uid,steps,path):backend.tools.editPicture(entry.text,steps,path)
    }
    onClosed:{entry={};steps=[];save.close()}
    Dialogs.FileDialog{id:save;fileMode:Dialogs.FileDialog.SaveFile;defaultSuffix:"png";nameFilters:["PNG (*.png)"];onAccepted:panel.output(selectedFile)}
    ColumnLayout{
        anchors.fill:parent;spacing:Theme.gap
        RowLayout{
            Label{text:"图片标注";font.bold:true;font.pixelSize:18;color:Theme.ink;Layout.fillWidth:true}
            GlassButton{text:"撤回";enabled:panel.steps.length>0;onClicked:panel.steps=panel.steps.slice(0,-1)}
            GlassButton{text:"重置";enabled:panel.steps.length>0;onClicked:panel.steps=[]}
            GlassButton{text:"关闭";onClicked:panel.close()}
        }
        RowLayout{
            GlassChoice{id:mode;model:["方框","箭头","裁剪"];Layout.preferredWidth:105}
            Repeater{
                model:["#ff453a","#ffcc00","#0a84ff","#34c759","#ffffff","#1d1d1f"]
                Rectangle{
                    required property string modelData
                    implicitWidth:26;implicitHeight:26;radius:13;color:modelData
                    border.color:panel.ink===modelData?Theme.accent:Theme.stroke;border.width:panel.ink===modelData?3:1
                    TapHandler{onTapped:panel.ink=modelData}
                }
            }
            Label{text:"裁剪以最后一次选框为准";color:Theme.secondary;font.pixelSize:12}
        }
        Rectangle{
            color:Theme.field;radius:16;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            Image{
                id:photo;anchors.fill:parent;anchors.margins:6;source:panel.entry.image||""
                cache:false;asynchronous:true;sourceSize.width:1800;fillMode:Image.PreserveAspectFit
            }
            Canvas{
                id:marks;anchors.centerIn:parent;width:photo.paintedWidth;height:photo.paintedHeight
                property var draft:null
                property var saved:panel.steps
                onSavedChanged:requestPaint()
                onDraftChanged:requestPaint()
                onWidthChanged:requestPaint()
                onHeightChanged:requestPaint()
                onPaint:{
                    let ctx=getContext("2d");ctx.reset()
                    let crop=null
                    for(let s of (draft?saved.concat([draft]):saved)){
                        let x=s.x1*width,y=s.y1*height,b=s.x2*width,c=s.y2*height
                        if(s.tool==="裁剪"){crop=[Math.min(x,b),Math.min(y,c),Math.abs(x-b),Math.abs(y-c)];continue}
                        ctx.strokeStyle=s.color;ctx.lineWidth=s.pen*width;ctx.lineCap="round";ctx.lineJoin="round"
                        if(s.tool==="方框")ctx.strokeRect(x,y,b-x,c-y)
                        else{
                            let dx=b-x,dy=c-y,u=Math.min(.4,5*ctx.lineWidth/Math.max(1,Math.hypot(dx,dy)))
                            ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(b,c)
                            for(let k of [-.5,.5]){ctx.moveTo(b,c);ctx.lineTo(b-(dx-k*dy)*u,c-(dy+k*dx)*u)}
                            ctx.stroke()
                        }
                    }
                    if(crop){
                        let [x,y,w,h]=crop;ctx.fillStyle="rgba(0,0,0,0.48)"
                        ctx.fillRect(0,0,width,y);ctx.fillRect(0,y+h,width,height-y-h)
                        ctx.fillRect(0,y,x,h);ctx.fillRect(x+w,y,width-x-w,h)
                        ctx.strokeStyle="white";ctx.lineWidth=1;ctx.strokeRect(x,y,w,h)
                    }
                }
                MouseArea{
                    anchors.fill:parent;cursorShape:Qt.CrossCursor;enabled:photo.status===Image.Ready
                    onPressed:e=>{
                        if(panel.steps.length>=80){panel.status="最多 80 次标注";return}
                        panel.status=""
                        marks.draft={tool:mode.currentText,x1:e.x/width,y1:e.y/height,x2:e.x/width,y2:e.y/height,pen:3/width,color:panel.ink}
                    }
                    onPositionChanged:e=>{if(pressed && marks.draft)marks.draft=Object.assign({},marks.draft,{x2:Math.min(1,Math.max(0,e.x/width)),y2:Math.min(1,Math.max(0,e.y/height))})}
                    onReleased:{
                        let d=marks.draft;marks.draft=null
                        if(d && Math.hypot((d.x2-d.x1)*width,(d.y2-d.y1)*height)>4)panel.steps=panel.steps.concat([d])
                    }
                    onCanceled:marks.draft=null
                }
            }
        }
        RowLayout{
            Label{Layout.fillWidth:true;text:panel.status||"拖动鼠标标注，原图不变";color:Theme.secondary;wrapMode:Text.Wrap}
            GlassButton{text:"复制图片";onClicked:panel.output("")}
            GlassButton{text:"另存 PNG";accent:true;onClicked:save.open()}
        }
    }
}
