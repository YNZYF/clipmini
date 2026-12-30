import QtQuick

Item {
    id:board
    required property var host
    property var owner:null
    property var directRail:null
    property var activeRail:null
    function dismiss(){let r=activeRail;activeRail=null;if(r&&typeof r.close==="function")r.close()}
    property int source:-1
    property int targetIndex:-1
    property real dx:0
    property real dy:0
    property bool settling:false
    property real baseY:0
    property real rawY:0
    property real fingerY:0
    property int buffer:0
    property var slotIndexes:[]
    function readSlots(){
        let data={},indexes=[]
        for(const item of host.contentItem.children){
            let n=item.index
            if(Number.isInteger(n)&&n>=0&&n<host.count){data[n]={x:item.x,y:item.y,w:item.width,h:item.height};indexes.push(n)}
        }
        if(owner&&!data[source]&&slotsData[source]){data[source]=slotsData[source];indexes.push(source)}
        slotIndexes=indexes
        return data
    }
    Timer{
        interval:22;repeat:true
        running:!!board.owner&&!board.settling&&Math.abs(board.rawY)>8&&(board.fingerY+board.rawY<26||board.fingerY+board.rawY>board.host.height-26)
        onTriggered:{
            let v=board.host,p=board.fingerY+board.rawY
            let step=p<26?-Math.min(14,(26-p)*.45):p>v.height-26?Math.min(14,(p-v.height+26)*.45):0
            if(!step)return
            let y=Math.max(v.originY,Math.min(v.originY+v.contentHeight-v.height,v.contentY+step))
            if(Math.abs(y-v.contentY)<.5)return
            v.cacheBuffer=Math.max(board.buffer,Math.ceil(Math.abs(y-board.baseY))+120)
            v.contentY=y
            board.slotsData=board.readSlots()
            board.update(board.dx,board.rawY)
        }
    }
    property var slotsData:({})
    function begin(rail,pointY,direct){
        if(owner||!host.visible)return
        let data=readSlots(),i=rail.rowIndex
        if(i<0||!data[i])return
        host.cancelFlick()
        buffer=host.cacheBuffer;rawY=0;baseY=host.contentY;fingerY=pointY
        dismiss()
        slotsData=data;dx=0;dy=0;source=i;targetIndex=i;directRail=direct?rail:null;owner=rail
    }
    function update(x,y){
        if(!owner||settling)return
        rawY=y;const nx=owner.grid?x:0,ny=y+host.contentY-baseY
        if(dx!==nx)dx=nx;if(dy!==ny)dy=ny
        let from=slotsData[source],cx=from.x+from.w/2+dx,cy=from.y+from.h/2+dy
        let best=Infinity,goal=source
        for(const i of slotIndexes){
            let r=slotsData[i]
            if(!r)continue
            let distance=owner.grid?Math.hypot(cx-r.x-r.w/2,cy-r.y-r.h/2):Math.abs(cy-r.y-r.h/2)
            if(distance<best){best=distance;goal=i}
        }
        // Keep a small dead band between neighbouring slots so a shaky
        // pointer at the midpoint cannot make cards alternate every frame.
        const current=slotsData[targetIndex]
        if(goal!==targetIndex&&current){
            const old=owner.grid?Math.hypot(cx-current.x-current.w/2,cy-current.y-current.h/2):Math.abs(cy-current.y-current.h/2)
            if(old-best<5)return
        }
        targetIndex=goal
    }
    function displacement(i){
        if(!owner||i<0||!slotsData[i])return Qt.point(0,0)
        if(i===source)return Qt.point(dx,dy)
        let step=i>source&&i<=targetIndex?-1:i<source&&i>=targetIndex?1:0
        if(!step)return Qt.point(0,0)
        if(!owner.grid)return Qt.point(0,step*(slotsData[source].h+host.spacing))
        let a=slotsData[i],b=slotsData[i+step]
        return b?Qt.point(b.x-a.x,b.y-a.y):Qt.point(0,0)
    }
    function finish(){
        if(!owner||settling)return
        settling=true
        let a=slotsData[source],b=slotsData[targetIndex]
        dx=b.x-a.x
        dy=b.y-a.y+(targetIndex>source?b.h-a.h:0)
        if(Theme.motion)complete.restart()
        else commitDrop()
    }
    function commitDrop(){
        let rail=owner,i=targetIndex,from=source
        reset()
        if(rail&&rail.rowIndex===from&&i!==from&&i>=0&&i<host.count)rail.dropped(i)
    }
    function cancel(){if(owner)reset()}
    Shortcut{sequence:"Escape";enabled:!!board.owner||!!board.activeRail;onActivated:{board.cancel();board.dismiss()}}
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion&&board.settling)board.commitDrop()}}

    function reset(){
        complete.stop()
        let previous=owner
        owner=null;directRail=null;source=-1;targetIndex=-1;settling=false;slotsData=({});slotIndexes=[]
        if(previous&&host)host.cacheBuffer=buffer
    }
    Connections{
        target:board.host
        function onModelChanged(){board.dismiss();board.reset()}
        function onContentYChanged(){board.dismiss()}
        function onVisibleChanged(){if(!board.host.visible)board.reset()}
    }
    Timer{
        id:complete;interval:Theme.reorderTime+10
        onTriggered:board.commitDrop()
    }
}