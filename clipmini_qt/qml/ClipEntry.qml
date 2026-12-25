import QtQuick
Rectangle{
    id:row
    required property var modelData
    required property int index
    readonly property bool sorting:clipRail.moving
    z:sorting?15:1
    SwipeRail{
        id:clipRail
        rowIndex:row.index;orderBoard:row.ListView.view?row.ListView.view.orderBoard:null
        anchors.fill:parent
        tag:"clip"
        pinned:row.modelData.pinned
        onPin:backend.pinClip(row.modelData.text)
        onRemove:{let value=row.modelData.text;row.removing(value);backend.deleteClip(value)}
        onDropped:i=>{
            let list=row.ListView.view
            if(i>=0)backend.tools.sortClips(row.modelData.text,list.model[i].text)
        }
    }
    signal removing(string value)
    property bool fresh:false
    radius:14
    color:"transparent"
    HoverHandler{id:over}
    scale:over.hovered ? Theme.lift : 1
    Behavior on scale{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    Rectangle{
        anchors.fill:parent;anchors.topMargin:4;anchors.bottomMargin:-3;radius:row.radius;z:-2
        color:Theme.shade;opacity:over.hovered?1:0
        Behavior on opacity{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    }
    Rectangle{
        anchors.fill:parent;radius:row.radius;z:-1
        color:Theme.sheet;opacity:row.sorting?1:over.hovered?.94:0
        Behavior on opacity{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    }
    property real arrival:1
    onFreshChanged:if(fresh && Theme.motion)enter.restart()
    NumberAnimation{id:enter;target:row;property:"arrival";from:0;to:1;duration:Theme.slide;easing.type:Easing.OutCubic}
    transform:[Translate{y:-22*(1-row.arrival)},OrderShift{rail:clipRail}]
}
