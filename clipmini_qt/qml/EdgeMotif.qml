import QtQuick

// Four cached corner tiles. No paint calls on pointer movement or animation frames.
Item {
    Repeater {
        model:4
        Canvas {
            required property int index
            width:Math.min(332,parent.width*.46);height:Math.min(180,parent.height*.33)
            x:index%2?parent.width-width:0;y:index>=2?parent.height-height:0
            property int paletteIndex:Theme.tone
            onPaletteIndexChanged:requestPaint()
            property bool night:Theme.dark
            opacity:Theme.motifAlpha
            onNightChanged:requestPaint()
            onPaint:{
                const c=getContext("2d")
                c.reset()
                c.scale(width/332,height/180)
                if(index%2){c.translate(332,0);c.scale(-1,1)}
                if(index>=2){c.translate(0,180);c.scale(1,-1)}
                c.lineWidth=1.1
                c.strokeStyle=night?Theme.gold:Theme.cobalt
                c.fillStyle=night?Theme.jade:Theme.cobalt
                function vine(){
                    c.beginPath();c.moveTo(8,169)
                    c.bezierCurveTo(33,118,0,63,51,37)
                    c.bezierCurveTo(127,-3,190,45,327,6);c.stroke()
                    for(let i=0;i<5;i++){
                        c.save()
                        c.translate(51+i*51,[37,22,21,23,18][i])
                        c.scale(1-i*.12,1-i*.12)
                        c.beginPath()
                        c.bezierCurveTo(17,1,42,31,17,36)
                        c.bezierCurveTo(1,36,4,15,18,22)
                        c.bezierCurveTo(25,26,18,31,15,28);c.stroke()
                        if(night){
                            c.beginPath();c.moveTo(5,34);c.bezierCurveTo(-17,31,-4,9,7,19);c.stroke()
                        }else{
                            c.translate(0,4)
                            for(let j=0;j<6;j++){
                                c.rotate(Math.PI/3);c.beginPath();c.moveTo(0,0)
                                c.bezierCurveTo(-7,-6,-2,-10,0,-14)
                                c.bezierCurveTo(4,-9,6,-6,0,0);c.fill()
                            }
                        }
                        c.restore()
                    }
                }
                vine()
                c.scale(.55,.55);c.rotate(Math.PI/2);c.scale(1,-1);vine()
            }
        }
    }
}
