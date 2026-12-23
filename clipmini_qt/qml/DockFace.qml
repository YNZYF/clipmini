import QtQuick

// One translucent silhouette for both the 58 x 36 tab and its settings preview.
Item {
    id: face
    required property string kind
    property bool happy: false
    implicitWidth: 58
    implicitHeight: 36
    onKindChanged: art.requestPaint()
    onHappyChanged: art.requestPaint()
    Canvas {
        id: art
        width: 232
        height: 144
        anchors.centerIn: parent
        scale: 0.25
        smooth: true
        onAvailableChanged: if (available) requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.clearRect(0,0,width,height)
            c.scale(4,4)
            c.lineCap="round"
            c.lineJoin="round"
            const ink="#303655"
            function oval(x,y,rx,ry,color) {
                c.beginPath()
                c.ellipse(x-rx,y-ry,2*rx,2*ry)
                c.fillStyle=color
                c.fill()
            }
            function line(x,y,a,b,u,v,color,thickness) {
                c.beginPath()
                c.moveTo(x,y)
                c.quadraticCurveTo(a,b,u,v)
                c.lineWidth=thickness
                c.strokeStyle=color
                c.stroke()
            }
            function finish(light,dark,rim) {
                c.closePath()
                const fill=c.createLinearGradient(0,6,0,34)
                fill.addColorStop(0,light)
                fill.addColorStop(0.56,light)
                fill.addColorStop(1,dark)
                c.fillStyle=fill
                c.fill()
                c.strokeStyle=rim
                c.lineWidth=1.25
                c.stroke()
            }
            const cat=face.kind==="cat", bunny=face.kind==="bunny", star=face.kind==="star"
            let y=20, gap=6
            c.beginPath()
            if (cat) {
                c.moveTo(12,15)
                c.bezierCurveTo(11,0,13,0,23,8)
                c.quadraticCurveTo(29,6,35,8)
                c.bezierCurveTo(45,0,47,0,46,15)
                c.bezierCurveTo(53,28,43,33,29,33)
                c.bezierCurveTo(15,33,5,28,12,15)
                finish("#ffe3a2","#ffb562","#b96543")
                line(15,11,14,5,19,10,"#fa9b85",2)
                line(39,10,44,5,43,11,"#fa9b85",2)
                for (let i=-1;i<=1;i++) line(29+i*4,9,29+i*4,10,29+i*3,13-Math.abs(i),"#ea914b",2)
                oval(29,24,8,5,"#fff5dc")
                for(let side of [-1,1]) {
                    line(29+side*15,21,29+side*18,20,29+side*21,20,"#95533b",1.2)
                    line(29+side*15,24,29+side*18,25,29+side*20,26,"#95533b",1.2)
                }
            } else if (bunny) {
                c.moveTo(19,14)
                c.bezierCurveTo(8,-1,23,-4,26,12)
                c.lineTo(32,12)
                c.bezierCurveTo(35,-4,50,-1,39,14)
                c.bezierCurveTo(52,26,40,34,29,33)
                c.bezierCurveTo(18,34,6,26,19,14)
                finish("#fffaf9","#ffd3e4","#ad7190")
                line(19,5,21,7,22,11,"#ff9eb9",2.8)
                line(39,5,37,7,36,11,"#ff9eb9",2.8)
                y=21
            } else if (star) {
                c.moveTo(26,4)
                c.quadraticCurveTo(29,-1,32,4)
                c.lineTo(36,10)
                c.bezierCurveTo(51,11,50,15,41,22)
                c.bezierCurveTo(45,37,39,34,29,29.5)
                c.bezierCurveTo(19,34,13,37,17,22)
                c.bezierCurveTo(8,15,7,11,22,10)
                finish("#fff295","#ffb83d","#c17a29")
                line(26,10,27,8,29,6,"#fffdeb",2.2)
                y=18;gap=5
            } else {
                c.moveTo(14,31)
                c.bezierCurveTo(1,30,1,15,14,14)
                c.bezierCurveTo(16,0,36,-2,40,12)
                c.bezierCurveTo(55,10,59,30,44,31)
                c.quadraticCurveTo(39,33,35,31)
                c.quadraticCurveTo(29,35,22,31)
                c.quadraticCurveTo(18,33,14,31)
                finish("#ffffff","#acdfff","#568dc1")
                line(19,13,21,8,26,8,"#c8eaff",2.1)
                oval(42,16,2.2,1.35,"#e1f4ff")
            }
            for (let side of [-1,1]) {
                const x=29+side*gap
                oval(x+side*3.4,y+3.3,2.9,1.65,cat?"#ff987a":"#ffadba")
                if (face.happy || (star && side===1))
                    line(x-1.9,y+0.4,x,y-3.4,x+1.9,y+0.4,ink,1.7)
                else {
                    oval(x,y,1.65,2.2,ink)
                    oval(x-0.4,y-0.8,0.55,0.65,"#ffffff")
                }
            }
            if (cat || bunny) {
                line(26,y+3,27.5,y+5.7,29,y+2.7,ink,1.2)
                line(29,y+2.7,30.5,y+5.7,32,y+3,ink,1.2)
                oval(29,y+1.7,1.35,0.95,bunny?"#db7491":ink)
            } else {
                line(26.5,y+2,29,y+(face.happy?8:6.6),31.5,y+2,ink,1.55)
            }
        }
    }
}
