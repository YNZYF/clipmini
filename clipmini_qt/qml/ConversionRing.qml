import QtQuick
import QtQuick.Controls
import QtQuick.Window

Window {
    id:ring
    objectName:"conversionRing"
    title:stage===2?"轻延 · 格式转换":stage===3?"轻延 · 转换环进度":"轻延 · 拖拽识别"
    transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|(clickMode?0:Qt.WindowDoesNotAcceptFocus)
    color:"transparent"
    property var converter:backend.conversion
    property int stage:converter.ringStage
    property bool clickMode:converter.ringClickMode
    property var bounds:converter.ringGeometry
    property var meta:converter.ringMeta
    property var progress:converter.ringProgress
    property bool suppressIdle:false
    x:bounds.x;y:bounds.y;width:bounds.w;height:bounds.h
    // A completed toast must not cover the configuration and block drag editing.
    visible:stage>0&&!(stage===3&&progress.done&&suppressIdle)
    readonly property real baseR:Math.min(width,height)*.325
    readonly property real outerR:Math.min(width,height)/2-7
    readonly property real holeR:baseR*.35
    readonly property real fanR:baseR+(outerR-baseR)*.57
    readonly property var choices:converter.ringOptions
    readonly property int frontCount:meta.frontCount===undefined?Math.min(6,choices.length):meta.frontCount
    readonly property bool hasBack:frontCount>0&&choices.length>frontCount
    readonly property bool tabAvailable:converter.settings.flip_tab&&(clickMode||!converter.settings.modifier.includes("Alt"))
    property int face:0
    readonly property var sectors:face?choices.slice(frontCount):choices.slice(0,frontCount)
    property int hovered:-1
    property real glowAngle:-Math.PI/2
    property real glowLevel:0
    readonly property real glowTarget:angleFor(hovered>=0?hovered:0)
    onHoveredChanged: {
        if(hovered>=0){
            glowAngle+=normalize(glowTarget-glowAngle)
            glowLevel=1
        }else glowLevel=0
    }
    Behavior on glowAngle {enabled:Theme.motion&&ring.visible;NumberAnimation{duration:230;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
    Behavior on glowLevel {enabled:Theme.motion&&ring.visible;NumberAnimation{duration:180;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
    onGlowAngleChanged:paint.requestPaint()
    onGlowLevelChanged:paint.requestPaint()
    property int groupIndex:-1
    property int subHover:-1
    readonly property var childrenOfGroup:groupIndex>=0&&groupIndex<sectors.length?sectors[groupIndex].children:[]
    readonly property real groupAngle:angleFor(groupIndex)
    readonly property real spread:Math.min(Math.PI*1.15,Math.max(.55,childrenOfGroup.length*.52))
    property bool hadFocus:false
    property bool enteredDisk:false
    function angleFor(index){return -Math.PI/2+Math.max(index,0)*2*Math.PI/Math.max(1,sectors.length)}
    function normalize(a){return ((a+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI}
    function pointIndex(a,n){
        if(n<1)return -1
        return Math.floor(((a+Math.PI/2+2*Math.PI+Math.PI/n)%(2*Math.PI))/(2*Math.PI/n))
    }
    function openGroup(index){
        if(index<0||index>=sectors.length||!sectors[index].children.length)return
        groupIndex=index;subHover=-1;paint.requestPaint()
    }
    function clearGroup(){groupDelay.stop();groupIndex=-1;subHover=-1}
    function flipPage(){
        if(stage!==2||!hasBack)return
        face=1-face;hovered=-1;clearGroup()
        ringReveal.flash(.68);paint.requestPaint()
    }
    function updateHover(px,py) {
        if(stage!==2)return
        const oldHover=hovered,oldGroup=groupIndex,oldChild=subHover
        let dx=px-width/2,dy=py-height/2,d=Math.hypot(dx,dy),a=Math.atan2(dy,dx)
        if(!enteredDisk&&d<=outerR){enteredDisk=true;converter.mask(ring)}
        if(d<holeR){hovered=-1;clearGroup()}
        else if(d<=baseR+4){
            const i=pointIndex(a,sectors.length)
            if(i!==hovered){clearGroup();hovered=i;if(i>=0&&sectors[i].children.length)groupDelay.restart()}
            if(hovered>=0&&sectors[hovered].children.length&&d>=baseR*.92)openGroup(hovered)
            subHover=-1
        }else if(d<=outerR&&sectors.length){
            if(groupIndex<0&&hovered>=0&&sectors[hovered].children.length)openGroup(hovered)
            if(groupIndex>=0&&childrenOfGroup.length){
                let rel=normalize(a-groupAngle)
                subHover=rel>=-spread/2&&rel<spread/2?Math.floor((rel+spread/2)/spread*childrenOfGroup.length):-1
                if(subHover<0)hovered=-1
                else hovered=groupIndex
            }else hovered=-1
        }else{hovered=-1;clearGroup()}
        if(oldHover!==hovered||oldGroup!==groupIndex||oldChild!==subHover)paint.requestPaint()
    }
    function hit(){
        if(subHover>=0&&subHover<childrenOfGroup.length)return childrenOfGroup[subHover]
        if(hovered>=0&&hovered<sectors.length&&!sectors[hovered].group_only&&groupIndex===-1)
            return {action:sectors[hovered].action,quality:sectors[hovered].selected_quality||"默认"}
        if(hovered>=0&&hovered<sectors.length&&!sectors[hovered].group_only&&subHover<0&&mainHot)
            return {action:sectors[hovered].action,quality:sectors[hovered].selected_quality||"默认"}
        return null
    }
    property bool mainHot:false
    function track(px,py){
        mainHot=Math.hypot(px-width/2,py-height/2)<=baseR+4
        updateHover(px,py)
    }
    function urls(event){return Array.from(event.urls||[]).map(x=>String(x))}
    function chooseClick(){
        let h=hit()
        if(h)converter.clickRing(h.action,h.quality)
        else if(hovered>=0&&sectors[hovered].group_only)openGroup(hovered)
        else converter.close_ring()
    }
    function keyboardMove(step) {
        if(groupIndex>=0&&childrenOfGroup.length)subHover=(subHover+step+childrenOfGroup.length)%childrenOfGroup.length
        else if(sectors.length){hovered=(hovered+step+sectors.length)%sectors.length;mainHot=true}
        paint.requestPaint()
    }
    onStageChanged:{
        face=0;hovered=-1;groupIndex=-1;subHover=-1;groupDelay.stop();hadFocus=false;enteredDisk=false;mainHot=false
        leave.stop()
        if(stage===2){ringReveal.flash(.36);Qt.callLater(()=>{ring.face=(ring.meta.initialFace||ring.frontCount===0)?1:0;paint.requestPaint();converter.mask(ring);if(clickMode){ring.requestActivate();body.forceActiveFocus()}})}
        else {ringReveal.stop();ringReveal.amount=1;if(stage>0)Qt.callLater(()=>converter.mask(ring))}
        paint.requestPaint();progressPaint.requestPaint()
    }
    onActiveChanged:{
        if(stage===2&&clickMode){if(active)hadFocus=true;else if(hadFocus)converter.close_ring()}
    }
    onWidthChanged:if(stage>0)Qt.callLater(()=>converter.mask(ring))
    onHeightChanged:if(stage>0)Qt.callLater(()=>converter.mask(ring))
    onProgressChanged:progressPaint.requestPaint()
    Connections{target:converter;function onFlip(){if(!ring.clickMode)ring.flipPage()}}
    Timer{id:groupDelay;interval:230;onTriggered:if(ring.hovered>=0)ring.openGroup(ring.hovered)}
    Timer{id:leave;interval:85;onTriggered:if(stage===2&&!clickMode&&!dropZone.containsDrag)converter.close_ring()}

    // One almost transparent hit layer is present before the file list arrives, not a visible
    // gate or an extra user action. OLE itself supplies real local files to the drop target.
    Rectangle{anchors.fill:parent;visible:stage===1||stage===2;color:Qt.rgba(0,0,0,1/255)}
    FocusScope{
        id:body;anchors.fill:parent;visible:stage===2;focus:clickMode
        Keys.priority:Keys.BeforeItem
        Keys.onPressed:e=>{
            if(!clickMode)return
            if(e.key===Qt.Key_Escape){if(groupIndex>=0){clearGroup();paint.requestPaint()}else converter.close_ring();e.accepted=true}
            else if(e.key===Qt.Key_Tab&&ring.tabAvailable){flipPage();e.accepted=true}
            else if([Qt.Key_Left,Qt.Key_Up,Qt.Key_Right,Qt.Key_Down].includes(e.key)){keyboardMove(e.key===Qt.Key_Left||e.key===Qt.Key_Up?-1:1);e.accepted=true}
            else if(e.key===Qt.Key_Return||e.key===Qt.Key_Enter){chooseClick();e.accepted=true}
        }
        Accessible.role:Accessible.Pane
        Accessible.name:"格式转换环形菜单 "+(ring.meta.title||"")+" "+(ring.face?"背面":"正面")
        Accessible.description:"方向键选择扇区，回车确认，Esc取消"
        Item{
            id:art;anchors.fill:parent
            // The visual sector geometry exactly matches the OLE and mouse
            // hit regions, even on the very first frame or a rapid page flip.
            opacity:ringReveal.amount
            RevealMotion{
                id:ringReveal;enterTime:Theme.ringTime
                function flash(floor){if(!running)amount=floor;else amount=Math.max(floor,amount);play(true)}
            }
            Canvas{
                id:paint;anchors.fill:parent;antialiasing:true
                function arc(ctx,cx,cy,outer,inner,a,b,fill,border){
                    ctx.beginPath();ctx.arc(cx,cy,outer,a,b,false);ctx.arc(cx,cy,inner,b,a,true);ctx.closePath()
                    ctx.fillStyle=fill;ctx.fill();ctx.strokeStyle=border;ctx.lineWidth=1.2;ctx.lineJoin="round";ctx.stroke()
                }
                onPaint:{
                    let c=getContext("2d"),cx=width/2,cy=height/2,n=ring.sectors.length,R=ring.baseR,H=ring.holeR
                    c.reset()
                    if(!n||ring.stage!==2)return
                    let shadow=c.createRadialGradient(cx,cy,R-8,cx,cy,R+12)
                    shadow.addColorStop(0,Theme.shade);shadow.addColorStop(1,"transparent")
                    c.beginPath();c.arc(cx,cy,R+12,0,Math.PI*2);c.fillStyle=shadow;c.fill()
                    let foundation=c.createRadialGradient(cx,cy,0,cx,cy,R)
                    foundation.addColorStop(0,Theme.ground);foundation.addColorStop(.60,Theme.mist);foundation.addColorStop(.90,Theme.card);foundation.addColorStop(1,Theme.ceramicEdge)
                    c.beginPath();c.arc(cx,cy,R,0,2*Math.PI);c.fillStyle=foundation;c.fill()
                    let d=2*Math.PI/n
                    for(let i=0;i<n;i++){
                        let a=ring.angleFor(i),hot=ring.hovered===i||ring.groupIndex===i
                        let outer=R-2
                        let g=c.createRadialGradient(cx,cy,H+3,cx,cy,outer)
                        const energy=ring.glowLevel*Math.pow(Math.max(0,Math.cos(ring.normalize(a-ring.glowAngle))),5)
                        g.addColorStop(0,Theme.sheet)
                        g.addColorStop(.30,Qt.tint(Theme.card,Qt.rgba(Theme.selected.r,Theme.selected.g,Theme.selected.b,.20*energy)))
                        g.addColorStop(.75,Qt.tint(Theme.ceramicEdge,Qt.rgba(Theme.selected.r,Theme.selected.g,Theme.selected.b,.45*energy)))
                        g.addColorStop(.93,Qt.tint(Theme.mist,Qt.rgba(Theme.accent.r,Theme.accent.g,Theme.accent.b,.66*energy)))
                        g.addColorStop(1,Theme.sheet)
                        arc(c,cx,cy,outer,H+4,a-d/2+.028,a+d/2-.028,g,hot?Theme.ring:Theme.outline)
                        // A narrow optical lip and reflected glint, drawn only
                        // when selection/theme changes, not on an idle clock.
                        if(backend.tools.prefs.glass){
                            c.beginPath();c.arc(cx,cy,outer-2,a-d/2+.05,a+d/2-.05)
                            c.strokeStyle=energy>.08?Qt.rgba(1,1,1,.55+.42*energy):Theme.dark?"#699bc6da":"#dbffffff";c.lineWidth=1.25+2*energy;c.stroke()
                            if(energy>.03){
                                c.beginPath();c.arc(cx,cy,outer-6,a-d/2+.068,a+d/2-.068)
                                c.strokeStyle=Qt.rgba(Theme.accent.r,Theme.accent.g,Theme.accent.b,.44*energy);c.lineWidth=3.2;c.stroke()
                            }
                            c.beginPath();c.arc(cx,cy,H+6,a-d/2+.055,a+d/2-.055)
                            c.strokeStyle=hot?Theme.ring:Theme.stroke;c.lineWidth=1;c.stroke()
                        }
                    }
                    if(ring.groupIndex>=0&&ring.childrenOfGroup.length){
                        let step=ring.spread/ring.childrenOfGroup.length
                        for(let i=0;i<ring.childrenOfGroup.length;i++){
                            let a=ring.groupAngle-ring.spread/2+step*i
                            arc(c,cx,cy,ring.outerR,R+8,a+.02,a+step-.02,
                                ring.subHover===i?Theme.selected:Theme.sheet,ring.subHover===i?Theme.ring:Theme.outline)
                        }
                    }
                    let hub=c.createLinearGradient(cx,cy-H,cx,cy+H)
                    hub.addColorStop(0,Theme.sheet);hub.addColorStop(1,Theme.ground)
                    c.beginPath();c.arc(cx,cy,H,0,2*Math.PI);c.fillStyle=hub;c.fill()
                    c.strokeStyle=Theme.outline;c.lineWidth=1.1;c.stroke()
                    c.beginPath();c.arc(cx,cy,H-2,Math.PI,2*Math.PI);c.strokeStyle=Theme.stroke;c.lineWidth=1.1;c.stroke()
                }
                Connections{target:Theme;function onDarkChanged(){paint.requestPaint()}function onToneChanged(){paint.requestPaint()}}
            }
            Repeater{
                model:ring.sectors
                delegate:Column{
                    required property int index;required property var modelData
                    readonly property real a:ring.angleFor(index)
                    readonly property real shift:ring.hovered===index||ring.groupIndex===index?5:0
                    width:82;spacing:1
                    x:ring.width/2+Math.cos(a)*(ring.baseR*.69+shift)-width/2
                    y:ring.height/2+Math.sin(a)*(ring.baseR*.69+shift)-height/2
                    Behavior on x{enabled:Theme.motion;NumberAnimation{duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
                    Behavior on y{enabled:Theme.motion;NumberAnimation{duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
                    Label{width:parent.width;text:modelData.label;font.pixelSize:modelData.label.length>5?13:17;font.bold:true;horizontalAlignment:Text.AlignHCenter;color:ring.hovered===index||ring.groupIndex===index?Theme.accent:Theme.ink;elide:Text.ElideRight}
                    Label{width:parent.width;text:modelData.group_only?"展开 ›":modelData.children.length?"预设 ›":modelData.hint;font.pixelSize:10;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;color:Theme.secondary}
                }
            }
            Repeater{
                model:ring.childrenOfGroup
                delegate:Column{
                    required property int index;required property var modelData
                    readonly property real a:ring.groupAngle-ring.spread/2+(index+.5)*ring.spread/ring.childrenOfGroup.length
                    width:75;spacing:1
                    x:ring.width/2+Math.cos(a)*ring.fanR-width/2
                    y:ring.height/2+Math.sin(a)*ring.fanR-height/2
                    Label{width:parent.width;text:modelData.label;font.pixelSize:12;font.bold:true;horizontalAlignment:Text.AlignHCenter;color:ring.subHover===index?"white":Theme.ink;elide:Text.ElideRight}
                    Label{width:parent.width;text:modelData.hint;font.pixelSize:10;horizontalAlignment:Text.AlignHCenter;color:ring.subHover===index?"white":Theme.secondary;elide:Text.ElideRight}
                }
            }
            Column{
                anchors.centerIn:parent;width:ring.holeR*1.88;spacing:3
                Label{
                    width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight
                    text:ring.meta.preview?"布局预览":ring.meta.title||"格式转换";font.pixelSize:15;font.bold:true;color:Theme.ink
                }
                Label{width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight
                    text:ring.subHover>=0&&ring.childrenOfGroup[ring.subHover]?ring.childrenOfGroup[ring.subHover].label:ring.hovered>=0&&ring.sectors[ring.hovered]?ring.sectors[ring.hovered].label:(ring.meta.files||1)+" 个文件";font.pixelSize:11;color:Theme.accent}
                Label{width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;text:ring.hasBack?(ring.face?"背面":"正面")+" · "+(ring.tabAvailable?"Tab":"")+(ring.tabAvailable&&converter.settings.flip_wheel?"/":"")+(converter.settings.flip_wheel?"滚轮":""):"中心取消";font.pixelSize:10;color:Theme.secondary}
                Label{width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;visible:ring.hasBack;text:"中心 / Esc 取消";font.pixelSize:9;color:Theme.secondary}
            }
        }
        MouseArea{
            anchors.fill:parent;enabled:clickMode;hoverEnabled:true
            onPositionChanged:e=>ring.track(e.x,e.y)
            onClicked:e=>{ring.track(e.x,e.y);ring.chooseClick()}
            onWheel:e=>{if(converter.settings.flip_wheel)ring.flipPage()}
        }
    }
    DropArea{
        id:dropZone;anchors.fill:parent;enabled:stage>0&&stage<3&&!clickMode
        onEntered:drag=>{
            leave.stop()
            if(!drag.hasUrls||!converter.enterRing(ring.urls(drag))){drag.accepted=false;return}
            drag.accept(Qt.CopyAction);ring.track(drag.x,drag.y)
        }
        onPositionChanged:drag=>{
            if(stage===2){
                ring.track(drag.x,drag.y)
                if(ring.hit())drag.accept(Qt.CopyAction)
                else drag.accept(Qt.IgnoreAction)
            }
        }
        onExited:if(stage===2)leave.restart()
        onDropped:drop=>{
            ring.track(drop.x,drop.y);let h=ring.hit()
            if(h&&converter.dropRing(h.action,h.quality,ring.urls(drop)))drop.accept(Qt.CopyAction)
            else{drop.accepted=false;converter.close_ring()}
        }
    }
    Item{
        anchors.fill:parent;visible:stage===3
        Canvas{
            id:progressPaint;anchors.fill:parent;antialiasing:true
            onPaint:{
                let c=getContext("2d"),x=width/2,y=height/2,R=Math.min(width,height)/2-7
                c.reset();c.beginPath();c.arc(x,y,R,0,2*Math.PI);c.fillStyle=Theme.sheet;c.fill();c.strokeStyle=Theme.stroke;c.stroke()
                c.lineWidth=7;c.lineCap="round";c.beginPath();c.arc(x,y,R-9,0,2*Math.PI);c.strokeStyle=Theme.button;c.stroke()
                c.beginPath();c.arc(x,y,R-9,-Math.PI/2,-Math.PI/2+2*Math.PI*Math.max(0,Math.min(1,(ring.progress.percent||0)/100)))
                c.strokeStyle=ring.progress.done&&!ring.progress.ok?Theme.warning:Theme.accent;c.stroke()
            }
        }
        Column{
            anchors.centerIn:parent;spacing:7
            Loader{
                anchors.horizontalCenter:parent.horizontalCenter
                active:ring.stage===3&&!ring.progress.done;visible:active
                sourceComponent:Component{RollingNumber{value:ring.progress.percent||0;pixelSize:24;bold:true;ink:Theme.accent}}
            }
            Label{anchors.horizontalCenter:parent.horizontalCenter;visible:ring.progress.done;text:ring.progress.ok?"✓":"!";font.pixelSize:24;font.bold:true;color:ring.progress.ok?Theme.success:Theme.warning}
            Label{anchors.horizontalCenter:parent.horizontalCenter;text:ring.progress.done?(ring.progress.ok?"转换完成":"查看结果"):"本机转换中";font.pixelSize:12;color:Theme.ink}
            Row{
                anchors.horizontalCenter:parent.horizontalCenter;spacing:4
                GlassButton{visible:!ring.progress.done;text:"取消";quiet:true;onClicked:converter.cancelRingProgress()}
                GlassButton{text:ring.progress.done?"查看":"收起";quiet:true;onClicked:converter.close_ring()}
            }
        }
    }
}
