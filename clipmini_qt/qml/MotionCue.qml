import QtQuick
Item{
    id:cue
    property string mode:"spark"
    property real radius:12
    property color ink:Theme.accent
    property point hotspot:Qt.point(width/2,height/2)
    readonly property real bleed:28
    property real phase:0
    signal ended()
    function play(){run.stop();phase=0;canvas.requestPaint();if(Theme.motion)run.start();else ended()}
    NumberAnimation{id:run;target:cue;property:"phase";from:0;to:1;duration:cue.mode==="shine"?980:520;easing.type:Easing.Linear;onFinished:cue.ended()}
    onPhaseChanged:canvas.requestPaint()
    Canvas{
        id:canvas;objectName:cue.mode==="spark"?"clickSparkCanvas":"shineBeamCanvas"
        anchors.fill:parent;anchors.margins:-cue.bleed;antialiasing:true
        onPaint:{
            const c=getContext("2d"),t=cue.phase,w=cue.width,h=cue.height,r=Math.min(cue.radius,w/2,h/2)
            c.reset();c.lineCap="round";c.lineJoin="round"
            const a=cue.ink
            if(cue.mode==="spark"){
                const cx=cue.bleed+Math.max(0,Math.min(w,cue.hotspot.x)),cy=cue.bleed+Math.max(0,Math.min(h,cue.hotspot.y))
                for(let i=0;i<10;i++){
                    const ang=i*2*Math.PI/10-.08
                    const cs=Math.cos(ang),sn=Math.sin(ang)
                    const start=5+Math.sqrt(t)*32,end=start+3+9*(1-t)
                    const opacity=Math.pow(1-t,.9)
                    c.beginPath();c.moveTo(cx+cs*start,cy+sn*start);c.lineTo(cx+cs*end,cy+sn*end)
                    c.strokeStyle=Qt.rgba(Theme.accent.r,Theme.accent.g,Theme.accent.b,opacity*.92);c.lineWidth=4.2-1.5*t;c.stroke()
                    c.strokeStyle=Qt.rgba(1,1,1,opacity*.82);c.lineWidth=1.6;c.stroke()
                }
            }else{
                // Traverse the full rounded perimeter, not a rectangular sweep.
                const x=cue.bleed+.5,y=cue.bleed+.5,W=Math.max(1,w-1),H=Math.max(1,h-1),R=Math.min(r,W/2,H/2)
                const L=2*(W+H-4*R)+2*Math.PI*R,straightW=W-2*R,straightH=H-2*R,Q=Math.PI*R/2
                function pt(v){
                    let d=((v%L)+L)%L
                    if(d<straightW)return [x+R+d,y]
                    d-=straightW;if(d<Q){let a=-Math.PI/2+d/R;return [x+W-R+R*Math.cos(a),y+R+R*Math.sin(a)]}
                    d-=Q;if(d<straightH)return [x+W,y+R+d]
                    d-=straightH;if(d<Q){let a=d/R;return [x+W-R+R*Math.cos(a),y+H-R+R*Math.sin(a)]}
                    d-=Q;if(d<straightW)return [x+W-R-d,y+H]
                    d-=straightW;if(d<Q){let a=Math.PI/2+d/R;return [x+R+R*Math.cos(a),y+H-R+R*Math.sin(a)]}
                    d-=Q;if(d<straightH)return [x,y+H-R-d]
                    d-=straightH;let b=Math.PI+d/R;return [x+R+R*Math.cos(b),y+R+R*Math.sin(b)]
                }
                if(L>1&&R>.1){
                    let head=t*L
                    for(let i=0;i<20;i++){
                        let u=pt(head-i*L*.009),v=pt(head-(i+1)*L*.009),alpha=Math.pow(1-i/20,1.65)
                        c.beginPath();c.moveTo(u[0],u[1]);c.lineTo(v[0],v[1]);c.strokeStyle=Qt.rgba(Theme.accent.r,Theme.accent.g,Theme.accent.b,alpha*.30);c.lineWidth=3.2+alpha*4;c.stroke()
                        c.strokeStyle=Qt.rgba(a.r,a.g,a.b,alpha*.98);c.lineWidth=1.5+alpha*2.7;c.stroke()
                    }
                }
            }
        }
    }
}
