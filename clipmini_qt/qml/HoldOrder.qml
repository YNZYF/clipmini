import QtQuick

Item {
    id:board
    required property var host
    property var owner:null
    property var activeRail:null
    function dismiss(){if(activeRail)activeRail.close()}
    property int source:-1
    property int targetIndex:-1
    property real dx:0
    property real dy:0
    property bool settling:false
    property var slotsData:[]
    function begin(rail){
        if(owner||!host.visible)return
        let data=[],i=rail.rowIndex
        if(i<0)return
        for(let n=0;n<host.count;n++){
            let item=host.itemAtIndex(n)
            if(item)data[n]={x:item.x,y:item.y,w:item.width,h:item.height}
        }
        if(!data[i])return
        dismiss()
        slotsData=data;dx=0;dy=0;source=i;targetIndex=i;owner=rail
    }
    function update(x,y){
        if(!owner||settling)return
        dx=owner.grid?x:0;dy=y
        let from=slotsData[source],cx=from.x+from.w/2+dx,cy=from.y+from.h/2+dy
        let best=Infinity,goal=source
        for(let i=0;i<slotsData.length;i++){
            let r=slotsData[i]
            if(!r)continue
            let distance=owner.grid?Math.hypot(cx-r.x-r.w/2,cy-r.y-r.h/2):Math.abs(cy-r.y-r.h/2)
            if(distance<best){best=distance;goal=i}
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
        complete.restart()
    }
    function reset(){
        complete.stop()
        owner=null;source=-1;targetIndex=-1;settling=false;slotsData=[]
    }
    Connections{
        target:board.host
        function onModelChanged(){board.dismiss();board.reset()}
        function onContentYChanged(){board.dismiss()}
        function onVisibleChanged(){if(!board.host.visible)board.reset()}
    }
    Timer{
        id:complete;interval:Theme.motion?155:1
        onTriggered:{
            let rail=board.owner,i=board.targetIndex,from=board.source
            board.reset()
            if(rail&&rail.rowIndex===from&&i!==from&&i>=0&&i<board.host.count)rail.dropped(i)
        }
    }
}