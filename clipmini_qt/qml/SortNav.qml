import QtQuick
Item {
    id:nav
    property bool horizontal:false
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
    onVisibleChanged:if(!visible)moving=""
}