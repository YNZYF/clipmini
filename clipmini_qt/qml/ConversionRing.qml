import QtQuick
import QtQuick.Controls
import QtQuick.Window

Window{
    id:ring
    objectName:"conversionRing"
    title:"轻延 · 格式转换"
    transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus
    color:"transparent"
    property var converter:backend.conversion
    property int stage:converter.ringStage
    property var bounds:converter.ringGeometry
    x:bounds.x;y:bounds.y;width:bounds.w;height:bounds.h
    visible:stage>0
    readonly property real radius:Math.min(width,height)/2-5
    readonly property int perPage:7
    readonly property var options:converter.ringOptions
    property int page:0
    readonly property var sectors:options.slice(page*perPage,(page+1)*perPage)
    property int hovered:-1
    property int primary:-1
    property int presetHover:-1
    property var presets:["原画","高清","均衡","小体积"]
    property bool touching:false
    function flipPage(){
        if(stage!==2||options.length<=perPage)return
        page=(page+1)%Math.ceil(options.length/perPage);primary=-1;hovered=-1;presetHover=-1;paint.requestPaint()
    }
    function pointIndex(dx,dy,n){
        if(n<1)return -1
        let a=(Math.atan2(dy,dx)+Math.PI/2+2*Math.PI+Math.PI/n)%(2*Math.PI)
        return Math.floor(a/(2*Math.PI/n))
    }
    function updateHover(px,py){
        let dx=px-width/2,dy=py-height/2,d=Math.sqrt(dx*dx+dy*dy)
        if(d>radius || d<44){hovered=-1;presetHover=-1}
        else if(primary>=0 && d<radius*.54){
            presetHover=pointIndex(dx,dy,4);hovered=-1
        }else if(d>=radius*.54){
            let next=pointIndex(dx,dy,sectors.length)
            if(next!==hovered){
                hovered=next;presetHover=-1
                if(primary!==next){primary=-1;secondary.stop();if(next>=0&&sectors[next].quality)secondary.restart()}
            }
        }
        paint.requestPaint()
    }
    function urls(event){return Array.from(event.urls||[]).map(x=>String(x))}
    onStageChanged:{
        page=0;hovered=-1;primary=-1;presetHover=-1;touching=false
        secondary.stop()
        if(stage>0){surface.opacity=0;fade.restart();Qt.callLater(()=>converter.mask(ring))}
        paint.requestPaint()
    }
    onVisibleChanged:if(visible)Qt.callLater(()=>converter.mask(ring))
    onWidthChanged:if(stage>0)Qt.callLater(()=>converter.mask(ring))
    onHeightChanged:if(stage>0)Qt.callLater(()=>converter.mask(ring))
    Connections{target:converter;function onFlip(){ring.flipPage()}}
    Timer{id:secondary;interval:480;onTriggered:if(ring.hovered>=0&&ring.sectors[ring.hovered].quality){ring.primary=ring.hovered;paint.requestPaint()}}
    Timer{id:leave;interval:150;onTriggered:if(stage===2&&!dropZone.containsDrag)converter.close_ring()}
    Item{
        id:surface;anchors.fill:parent;opacity:1
        NumberAnimation{id:fade;target:surface;property:"opacity";from:.12;to:1;duration:Theme.motion?180:1;easing.type:Easing.OutCubic}
        Rectangle{
            anchors.fill:parent;visible:ring.stage===1;radius:24;color:Theme.card;border.width:1;border.color:Theme.ring
            Row{
                anchors.centerIn:parent;spacing:7
                Label{text:"◉";font.pixelSize:22;color:Theme.accent}
                Label{text:"拖入 · 选择目标格式";font.pixelSize:14;font.bold:true;color:Theme.ink;anchors.verticalCenter:parent.verticalCenter}
            }
        }
        Canvas{
            id:paint;anchors.fill:parent;visible:ring.stage===2;antialiasing:true
            function arcSlice(ctx,cx,cy,outer,inner,start,end,fill){
                ctx.beginPath();ctx.arc(cx,cy,outer,start,end,false);ctx.arc(cx,cy,inner,end,start,true);ctx.closePath()
                ctx.fillStyle=fill;ctx.fill();ctx.strokeStyle=Theme.ring;ctx.lineWidth=1;ctx.stroke()
            }
            onPaint:{
                let ctx=getContext("2d"),cx=width/2,cy=height/2,R=ring.radius,n=ring.sectors.length
                ctx.reset()
                const g=ctx.createRadialGradient(cx,cy,10,cx,cy,R)
                g.addColorStop(0,Theme.ground);g.addColorStop(.7,Theme.card);g.addColorStop(1,Theme.mist)
                ctx.beginPath();ctx.arc(cx,cy,R,0,Math.PI*2);ctx.fillStyle=g;ctx.fill();ctx.strokeStyle=Theme.ring;ctx.lineWidth=2;ctx.stroke()
                if(!n)return
                let d=2*Math.PI/n
                for(let i=0;i<n;i++){
                    let a=-Math.PI/2+i*d
                    arcSlice(ctx,cx,cy,R-4,R*.55,a-d/2+.015,a+d/2-.015,
                        ring.hovered===i||ring.primary===i?Theme.highlight:Theme.sheet)
                }
                if(ring.primary>=0){
                    for(let i=0;i<4;i++){
                        let a=-Math.PI/2+i*Math.PI/2
                        arcSlice(ctx,cx,cy,R*.53,45,a-Math.PI/4+.02,a+Math.PI/4-.02,
                            ring.presetHover===i?Theme.highlight:Theme.card)
                    }
                }
                ctx.beginPath();ctx.arc(cx,cy,ring.primary>=0?42:R*.50,0,Math.PI*2)
                ctx.fillStyle=Theme.ground;ctx.fill();ctx.strokeStyle=Theme.ring;ctx.stroke()
            }
            Connections{target:Theme;function onDarkChanged(){paint.requestPaint()}function onToneChanged(){paint.requestPaint()}}
        }
        Repeater{
            model:ring.stage===2?ring.sectors:[]
            delegate:Column{
                required property int index
                required property var modelData
                readonly property real angle:-Math.PI/2+index*2*Math.PI/Math.max(1,ring.sectors.length)
                width:92;spacing:1
                x:ring.width/2+Math.cos(angle)*ring.radius*.77-width/2
                y:ring.height/2+Math.sin(angle)*ring.radius*.77-height/2
                Label{width:parent.width;text:modelData.label;font.pixelSize:20;font.bold:true;horizontalAlignment:Text.AlignHCenter;color:ring.hovered===index||ring.primary===index?Theme.accent:Theme.ink}
                Label{width:parent.width;text:modelData.hint;font.pixelSize:10;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;color:Theme.secondary}
            }
        }
        Repeater{
            model:ring.stage===2&&ring.primary>=0?ring.presets:[]
            delegate:Label{
                required property int index;required property string modelData
                readonly property real a:-Math.PI/2+index*Math.PI/2
                text:modelData;font.pixelSize:11;font.bold:ring.presetHover===index;color:Theme.ink
                x:ring.width/2+Math.cos(a)*ring.radius*.38-width/2
                y:ring.height/2+Math.sin(a)*ring.radius*.38-height/2
            }
        }
        Column{
            visible:ring.stage===2;anchors.centerIn:parent;spacing:4
            Label{anchors.horizontalCenter:parent.horizontalCenter;text:ring.primary>=0?"取消":"格式转换";color:Theme.ink;font.pixelSize:ring.primary>=0?14:18;font.bold:true}
            Label{visible:ring.primary<0;anchors.horizontalCenter:parent.horizontalCenter;text:ring.hovered>=0&&ring.sectors[ring.hovered]&&ring.sectors[ring.hovered].quality?"停留展开质量预设":"拖到扇区后松手";font.pixelSize:11;color:Theme.secondary}
            Label{visible:ring.primary<0&&ring.options.length>ring.perPage;anchors.horizontalCenter:parent.horizontalCenter;text:"第 "+(ring.page+1)+"/"+Math.ceil(ring.options.length/ring.perPage)+" 页  ·  Tab / 滚轮";font.pixelSize:11;color:Theme.accent}
            Label{visible:ring.primary<0;anchors.horizontalCenter:parent.horizontalCenter;text:"中心或 Esc 取消";font.pixelSize:10;color:Theme.secondary}
        }
    }
    DropArea{
        id:dropZone;anchors.fill:parent;enabled:ring.stage>0
        onEntered:drag=>{
            leave.stop()
            if(!drag.hasUrls||!converter.enterRing(ring.urls(drag))){drag.accepted=false;return}
            drag.accept(Qt.CopyAction);ring.touching=true;ring.updateHover(drag.x,drag.y)
        }
        onPositionChanged:drag=>{
            if(ring.stage===2){
                drag.accept(Qt.CopyAction);ring.updateHover(drag.x,drag.y)
            }
        }
        onExited:{ring.touching=false;if(ring.stage===2)leave.restart()}
        onDropped:drop=>{
            ring.updateHover(drop.x,drop.y)
            let idx=ring.presetHover>=0?ring.primary:ring.hovered
            if(idx>=0&&idx<ring.sectors.length&&converter.dropRing(ring.sectors[idx].action,ring.presetHover>=0?ring.presets[ring.presetHover]:"默认",ring.urls(drop)))drop.accept(Qt.CopyAction)
            else{drop.accepted=false;converter.close_ring()}
        }
    }
}
