import QtQuick
Rectangle{
    id:row
    required property var modelData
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
        color:Theme.sheet;opacity:over.hovered?.94:0
        Behavior on opacity{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    }
    property real arrival:1
    onFreshChanged:if(fresh && Theme.motion)enter.restart()
    NumberAnimation{id:enter;target:row;property:"arrival";from:0;to:1;duration:Theme.slide;easing.type:Easing.OutCubic}
    transform:Translate{y:-22*(1-row.arrival)}
}
