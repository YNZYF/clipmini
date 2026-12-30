import QtQuick
import QtQuick.Window
import "DockCatalog.js" as Catalog

// One translucent silhouette for both the 58 x 36 tab and its settings preview.
Item {
    id: face
    required property string kind
    property bool happy: false
    property real sizeFactor: 1
    implicitWidth: 58*sizeFactor
    implicitHeight: 36*sizeFactor
    property bool motion: true
    property bool idle: true
    readonly property bool live: motion && visible && Window.window !== null && Window.window.visible && kind !== "text"
    readonly property bool animal:Catalog.isAnimal(kind)
    property real pulse: 0
    property real breath:0
    property int lid: 0
    readonly property real tilt: ({cloud:2,cat:-8,bunny:4,star:13,panda:7,frog:0,penguin:-9,ghost:8,peach:-5})[kind] || 0
    readonly property real spring: kind==="frog" ? 1.2 : kind==="bunny" ? 0.8 : 1
    function settle() {
        bounce.stop()
        blink.stop()
        breathing.stop()
        pulse=0
        breath=0
        lid=0
    }
    function react() {
        settle()
        if (live && happy) bounce.restart()
        if(!animal)art.requestPaint()
    }
    onKindChanged: react()
    onHappyChanged: react()
    onLiveChanged: if (!live) settle()
    onLidChanged: if(!animal)art.requestPaint()
    SequentialAnimation {
        id: bounce
        NumberAnimation { target:face; property:"pulse"; to:-0.72; duration:58; easing.type:Easing.OutQuad }
        NumberAnimation { target:face; property:"pulse"; to:1; duration:94; easing.type:Easing.OutCubic }
        NumberAnimation { target:face; property:"pulse"; to:-0.27; duration:88; easing.type:Easing.InOutSine }
        NumberAnimation { target:face; property:"pulse"; to:0; duration:90; easing.type:Easing.OutQuad }
    }
    Timer {
        objectName:"dockIdleTimer"
        interval: 2900 + Math.floor(Math.random()*2500)
        repeat:true
        running: face.live && face.idle && !face.happy
        onTriggered: {
            if(face.kind!=="jelly-seal")blink.restart()
            if(face.animal)breathing.restart()
            interval=2700+Math.floor(Math.random()*2900)
        }
    }
    SequentialAnimation {
        id: blink
        ScriptAction { script: face.lid=1 }
        PauseAnimation { duration: 38 }
        ScriptAction { script: face.lid=2 }
        PauseAnimation { duration: 83 }
        ScriptAction { script: face.lid=1 }
        PauseAnimation { duration: 42 }
        ScriptAction { script: face.lid=0 }
    }
    // Only selected, visible animals breathe occasionally; there is no
    // permanent animation loop or texture decoding in the collapsed library.
    SequentialAnimation {
        id:breathing
        NumberAnimation{target:face;property:"breath";to:1;duration:390;easing.type:Easing.InOutSine}
        NumberAnimation{target:face;property:"breath";to:0;duration:510;easing.type:Easing.InOutSine}
    }
    transform: [
        Scale {
            origin.x:face.width/2;origin.y:face.height/2
            xScale:1-0.102*face.pulse*face.spring+.018*face.breath
            yScale:1+0.096*face.pulse*face.spring-0.012*face.lid+.025*face.breath
        },
        Rotation { origin.x:face.width/2;origin.y:face.height/2;angle:face.tilt*face.pulse },
        Translate { y:(-0.5*face.pulse+0.18*face.lid)*face.sizeFactor }
    ]
    Loader {
        id:animalArt
        anchors.centerIn:parent
        active:face.animal&&face.visible
        sourceComponent:Component{
            Item {
                width:Math.min(face.width*.96,face.height*1.17);height:width
                // Bounded decoded image sizes maintain crisp high-DPI edges
                // without retaining every sprite at its original resolution.
                readonly property int rasterPixels:width*Screen.devicePixelRatio<=96?96:width*Screen.devicePixelRatio<=160?160:256
                Image{
                    id:rest;objectName:"jellyRest"
                    readonly property bool assetReady:status===Image.Ready
                    anchors.fill:parent;source:"mascots/"+face.kind+"-rest.webp"
                    visible:!closed.visible
                    fillMode:Image.PreserveAspectFit;smooth:true;mipmap:true;cache:false
                    sourceSize.width:parent.rasterPixels;sourceSize.height:parent.rasterPixels
                }
                Image{
                    id:closed;objectName:"jellyBlink"
                    readonly property bool assetReady:status===Image.Ready
                    anchors.fill:parent;source:face.idle&&face.motion&&face.kind!=="jelly-seal"?"mascots/"+face.kind+"-blink.webp":""
                    visible:source!=""&&status===Image.Ready&&face.lid>0
                    fillMode:Image.PreserveAspectFit;smooth:true;mipmap:true;cache:false
                    sourceSize.width:parent.rasterPixels;sourceSize.height:parent.rasterPixels
                }
            }
        }
    }
    Canvas {
        id: art
        visible:!face.animal
        width: 232
        height: 144
        anchors.centerIn: parent
        scale: 0.25*face.sizeFactor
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
            const panda=face.kind==="panda", frog=face.kind==="frog", penguin=face.kind==="penguin"
            const ghost=face.kind==="ghost", peach=face.kind==="peach"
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
            } else if (panda) {
                for (let s of [-1,1]) {
                    oval(29+s*13,9,6.4,6.4,ink)
                    oval(29+s*13,9,3.4,3.4,"#797896")
                }
                c.beginPath()
                c.ellipse(10,5,38,28)
                finish("#fffef8","#d4d6eb","#565979")
                for (let s of [-1,1]) oval(29+s*7,18,5,5.6,"#424562")
                y=18;gap=7
            } else if (frog) {
                c.moveTo(12,15)
                c.bezierCurveTo(10,2,23,1,26,10)
                c.lineTo(32,10)
                c.bezierCurveTo(35,1,48,2,46,15)
                c.bezierCurveTo(57,30,40,33,29,33)
                c.bezierCurveTo(18,33,1,30,12,15)
                finish("#aff497","#5ece9c","#318770")
                oval(29,27.4,12,4.7,"#e6ffc9")
                for (let s of [-1,1]) oval(29+s*9,12.6,5.1,5.3,"#fffef2")
                y=13;gap=9
            } else if (penguin) {
                c.moveTo(12,20)
                c.bezierCurveTo(13,-4,45,-4,46,20)
                c.bezierCurveTo(51,35,7,39,12,20)
                finish("#48678a","#223551","#243c62")
                for(let s of [-1,1]) {
                    oval(29+s*6,20,8.2,10.4,"#f5fcff")
                    line(29+s*16,18,29+s*21,22,29+s*20,face.happy?14:25,"#385579",4)
                    oval(29+s*8,31,4,1.7,"#ffb449")
                }
                oval(29,25,11,6,"#f5fcff")
                y=17
            } else if (ghost) {
                c.moveTo(13,19)
                c.bezierCurveTo(14,-2,43,-3,44,18)
                c.bezierCurveTo(45,25,54,32,42,30)
                c.quadraticCurveTo(37,36,32,30)
                c.quadraticCurveTo(26,36,22,30)
                c.bezierCurveTo(11,36,8,31,13,19)
                finish("#fffaff","#bdb6ff","#897cc9")
                for (let s of [-1,1])
                    line(29+s*13,22,29+s*20,23,29+s*20,face.happy?13:19,"#dedaff",5)
                y=16
            } else if (peach) {
                c.moveTo(29,11)
                c.quadraticCurveTo(28,1,14,3)
                c.quadraticCurveTo(18,12,29,11)
                c.quadraticCurveTo(33,1,44,4)
                c.quadraticCurveTo(41,13,29,11)
                finish("#95e7ad","#39ae84","#49966a")
                c.beginPath()
                c.moveTo(29,10)
                c.bezierCurveTo(10,-1,-1,24,29,33)
                c.bezierCurveTo(59,24,48,-1,29,10)
                finish("#ffe0cf","#ff899b","#d8607a")
                line(29,10,32,12,31,15,"#ffa29a",1.6)
                line(16,15,17,12,20,12,"#fff3de",2.2)
                y=19;gap=5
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
                const eye=panda?"#ffffff":ink
                if (face.lid===2)
                    line(x-1.7,y,x,y+1.3,x+1.7,y,eye,1.45)
                else if (face.happy || (star && side===1))
                    line(x-1.9,y+0.4,x,y-3.4,x+1.9,y+0.4,eye,1.7)
                else {
                    oval(x,y,1.65,face.lid?1:2.2,eye)
                    if (!face.lid) oval(x-0.4,y-0.8,0.55,0.65,panda?ink:"#ffffff")
                }
            }
            if (penguin) oval(29,21,3.4,face.happy?2.7:1.8,"#ffac2e")
            else if (frog) line(23,19,29,face.happy?28:24,35,19,ink,1.5)
            else if (cat || bunny || panda) {
                line(26,y+3,27.5,y+5.7,29,y+2.7,ink,1.2)
                line(29,y+2.7,30.5,y+5.7,32,y+3,ink,1.2)
                oval(29,y+1.7,1.35,0.95,bunny?"#db7491":ink)
            } else {
                line(26.5,y+2,29,y+(face.happy?8:6.6),31.5,y+2,ink,1.55)
            }
        }
    }
}
