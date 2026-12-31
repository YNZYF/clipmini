import QtQuick
Item {
    id:nav
    readonly property var localColors:Theme.forWindow(Window.window)
    property bool horizontal:false
    property string selection:""
    readonly property real selectedPos:horizontal?pill.x:pill.y
    readonly property bool hasSelection:order.includes(selection)
    function coverage(key,position){return hasSelection?Math.max(0,1-Math.abs(position-selectedPos)/Math.max(1,horizontal?stride-gap:cell)):0}
    Rectangle{
        id:pill;objectName:"sharedNavPill"
        visible:nav.hasSelection
        x:nav.horizontal?nav.positionOf(nav.selection):0
        y:nav.horizontal?0:nav.positionOf(nav.selection)
        width:nav.horizontal?nav.stride-nav.gap:nav.width
        height:nav.cell;radius:Math.min(height*.46,14)
        antialiasing:true;z:0
        color:nav.localColors===Theme.miniColors?nav.localColors.highlight:nav.localColors.selected; border.width:1;border.color:nav.localColors===Theme.miniColors?nav.localColors.ring:Theme.dark?"#f7d5a1":"#83b7f4"
        gradient:Gradient{
            GradientStop{position:0;color:nav.localColors===Theme.miniColors?Qt.lighter(nav.localColors.highlight,1.05):Qt.lighter(nav.localColors.selected,Theme.dark?1.28:1.35)}
            GradientStop{position:.56;color:nav.localColors===Theme.miniColors?nav.localColors.highlight:nav.localColors.selected}
            GradientStop{position:1;color:nav.localColors===Theme.miniColors?Qt.darker(nav.localColors.highlight,1.02):Qt.darker(nav.localColors.selected,1.14)}
        }
        Behavior on x{enabled:Theme.motion&&nav.visible&&!nav.moving;SpringAnimation{spring:4.4;damping:.32;epsilon:.25}}
        Behavior on y{enabled:Theme.motion&&nav.visible&&!nav.moving;SpringAnimation{spring:4.4;damping:.32;epsilon:.25}}
        Rectangle{
            anchors.fill:parent;anchors.margins:2;radius:Math.max(0,parent.radius-2)
            color:"transparent";border.color:"#45ffffff";border.width:1
        }
        Loader{
            id:sweep;anchors.fill:parent;active:nav.sweepRunning
            sourceComponent:Component{MotionCue{mode:"shine";radius:pill.radius;ink:"#eaffffff";onEnded:nav.sweepRunning=false}}
            onLoaded:item.play()
        }
    }
    property bool sweepRunning:false
    // A shared capsule carries its current light sweep into a new selection.
    // Rapid navigation must not restart the same full-width effect on every tap.
    onSelectionChanged:if(Theme.motion&&visible&&hasSelection&&!sweepRunning)sweepRunning=true
    Rectangle{
        id:targetWell;objectName:"navDropWell";visible:!!nav.moving
        x:nav.horizontal?nav.dest*nav.stride:0
        y:nav.horizontal?0:nav.dest*nav.stride
        width:nav.horizontal?nav.stride-nav.gap:nav.width;height:nav.cell
        radius:12;color:nav.localColors.hoverTint;border.width:2;border.color:nav.localColors.accent;z:0
        Behavior on x{enabled:Theme.motion;NumberAnimation{duration:Theme.reorderTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
        Behavior on y{enabled:Theme.motion;NumberAnimation{duration:Theme.reorderTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
    }
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion)nav.sweepRunning=false}}
    required property var keys
    property int gap:horizontal?2:6
    property int cell:horizontal?height:34
    implicitHeight:horizontal?28:keys.length*(cell+gap)-gap
    readonly property real stride:horizontal?(width+gap)/keys.length:cell+gap
    readonly property var saved:horizontal?backend.tools.prefs.quick_order:backend.tools.prefs.sidebar_order
    readonly property var order:{
        let valid=Array.from(new Set(saved.filter(k=>keys.includes(k))))
        return valid.concat(keys.filter(k=>!valid.includes(k)))
    }
    property string moving:""
    property real delta:0
    property int dest:-1
    function positionOf(key){
        let i=order.indexOf(key),a=order.indexOf(moving)
        if(a<0)return i*stride
        if(i===a)return i*stride+delta
        return (i+(i>a&&i<=dest?-1:i<a&&i>=dest?1:0))*stride
    }
    function finish(){
        if(!moving)return
        let next=order.slice(),i=next.indexOf(moving)
        next.splice(dest,0,next.splice(i,1)[0])
        moving=""
        if(dest!==i)backend.tools.configure(horizontal?{quick_order:next}:{sidebar_order:next})
    }
    Shortcut{sequence:"Escape";enabled:!!nav.moving;onActivated:{nav.moving="";nav.delta=0;nav.dest=-1}}
    onVisibleChanged:if(!visible){moving="";sweepRunning=false}
}