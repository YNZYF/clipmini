import QtQuick
Rectangle{
    id:row
    readonly property var localColors:Theme.forWindow(Window.window)
    required property var modelData
    required property int index
    // List rendering is deliberately bounded; all copy/paste, search and
    // full-preview actions still use the original complete modelData.text.
    readonly property string previewText:modelData.text.length>640?modelData.text.slice(0,640)+"…":modelData.text
    readonly property alias sortingRail:clipRail
    readonly property bool sorting:clipRail.moving
    z:sorting?15:1
    readonly property bool opened:clipRail.reveal>0
    readonly property bool stored:{let rev=backend.memory.revision;return backend.memory.contains(modelData.text)}
    property bool quick:false
    signal inspect(string label)
    Rectangle{
        x:0;anchors.verticalCenter:parent.verticalCenter;radius:1.5;width:3;height:parent.height*.56
        color:row.modelData.pinned?row.localColors.accent:row.localColors.success;visible:row.modelData.pinned||row.sorting
    }
    SwipeRail{
        id:clipRail
        rowIndex:row.index;orderBoard:row.ListView.view?row.ListView.view.orderBoard:null
        anchors.fill:parent
        tag:"clip"
        caption:row.modelData.image?"图片":row.previewText
        tools:(row.modelData.image?["复制","贴桌面"]:["复制","转待办","转记录","贴桌面"]).concat(row.stored?[]:["收藏"],row.quick?[]:row.modelData.image?["提字","标注"]:["AI","标签"])
        onAction:label=>{
            let t=row.modelData.text
            if(label==="复制")backend.copyClip(t)
            else if(label==="收藏")backend.memory.collect(t)
            else if(label==="转待办")backend.tools.clipsToTasks([t])
            else if(label==="转记录")backend.tools.transfer("notes",t)
            else if(label==="贴桌面"){let a=backend.tools.clipArea();backend.desktopPins.pinClip(t,"",a.cx,a.cy)}
            else row.inspect(label)
        }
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
    // Move only the background artwork on hover, not text or row hit targets.
    Rectangle{
        anchors.fill:parent;anchors.topMargin:4;anchors.bottomMargin:-3;radius:row.radius;z:-2
        color:row.localColors.shade;opacity:row.sorting?0.90:over.hovered?1:0
        scale:row.sorting?Theme.dragLift:1
        Behavior on scale{enabled:Theme.motion;NumberAnimation{duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve}}
        Behavior on opacity{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    }
    Rectangle{
        anchors.fill:parent;radius:row.radius;z:-1
        color:row.localColors.sheet;opacity:row.sorting?1:over.hovered?.94:0
        scale:row.sorting?Theme.dragLift:1
        Behavior on scale{enabled:Theme.motion;NumberAnimation{duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.settleCurve}}
        Behavior on opacity{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
    }
    property real arrival:1
    onFreshChanged:if(fresh && Theme.motion)enter.restart()
    NumberAnimation{id:enter;target:row;property:"arrival";from:0;to:1;duration:Theme.slide;easing.type:Easing.OutCubic}
    transform:[Translate{y:-22*(1-row.arrival)},OrderShift{rail:clipRail}]
}
