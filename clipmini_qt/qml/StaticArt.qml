import QtQuick
Canvas{
    id:art
    property int styleId:backend.tools.prefs.static_art || (Theme.dark?2:1)
    property bool night:Theme.dark
    onNightChanged:requestPaint()
    onStyleIdChanged:requestPaint()
    onVisibleChanged:if(visible)requestPaint()
    onWidthChanged:requestPaint()
    onHeightChanged:requestPaint()
    onPaint:{
        let c=getContext("2d");c.reset();c.scale(width/960,height/660)
        let n=styleId,tones=[[],["#175fad","#78b9e8"],["#db8c43","#35adac"],["#24837a","#85b5a1"],["#3867bf","#8aade8"],["#b75266","#edab95"]][n]||["#175fad","#78b9e8"]
        let g=c.createLinearGradient(0,0,960,660)
        g.addColorStop(0,tones[0]);g.addColorStop(.52,night?"#132838":"#ffffff");g.addColorStop(1,tones[1])
        c.fillStyle=g;c.globalAlpha=.24;c.fillRect(0,0,960,660)
        function flower(x,y,r,k){
            c.save();c.translate(x,y)
            for(let layer=0;layer<3;layer++){
                c.rotate(.22);c.scale(.73,.73)
                for(let i=0;i<k;i++){
                    c.rotate(2*Math.PI/k);c.beginPath();c.moveTo(0,0)
                    c.bezierCurveTo(-r*.26,-r*.38,-r*.29,-r*.74,0,-r)
                    c.bezierCurveTo(r*.29,-r*.74,r*.26,-r*.38,0,0)
                    c.fillStyle=tones[layer%2];c.globalAlpha=.15;c.fill()
                    c.strokeStyle=night?"#f6deb0":tones[0];c.globalAlpha=.43;c.lineWidth=1.7;c.stroke()
                    c.beginPath();c.moveTo(0,-r*.18);c.lineTo(0,-r*.83);c.stroke()
                }
            }
            c.restore()
        }
        if(n===3||n===4){
            c.fillStyle=n===3?"#ec8650":"#e7c680";c.globalAlpha=.65;c.beginPath();c.arc(774,124,61,0,7);c.fill()
            for(let i=0;i<9;i++){
                c.beginPath();c.moveTo(0,670)
                for(let x=0;x<=965;x+=3)c.lineTo(x,330+i*39+(n===3?76*Math.sin(x/83+i)+22*Math.cos(x/19+i):32*Math.cos(x/95+i*.6)))
                c.lineTo(965,670);c.fillStyle=tones[i%2];c.globalAlpha=.12;c.fill()
                c.strokeStyle=tones[0];c.globalAlpha=.25;c.stroke()
            }
        }else{
            for(let j=0;j<2;j++){
                c.save();if(j){c.translate(960,660);c.rotate(Math.PI)}
                for(let i=0;i<7;i++){
                    c.beginPath();c.moveTo(0,290+i*9);c.bezierCurveTo(250,345,210,-80+i*19,710,i*7)
                    c.strokeStyle=tones[i%2];c.lineWidth=i===3?8:1.6;c.globalAlpha=.32;c.stroke()
                }
                flower(78,94,218,n===2?16:n===5?5:9);flower(348,32,103,n===5?5:8);flower(14,443,128,n===2?12:6)
                if(n===2)for(let r=168;r<=192;r+=6){c.beginPath();c.arc(78,94,r,0,7);c.strokeStyle="#dcaa62";c.stroke()}
                c.restore()
            }
        }
    }
}