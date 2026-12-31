import QtQuick

// Allocate optional windows and popups at their actual entry point. A short
// lease covers fast reopen; closed surfaces can release their native scene.
QtObject {
    id: slot
    required property QtObject owner
    required property Component factory
    property var item:null
    property int retentionMs:2500
    readonly property bool visible:!!item && item.visible
    signal releasing(var surface)
    function ensure(){
        idle.stop()
        if(!item)item=factory.createObject(owner)
        return item
    }
    function schedule(){
        if(item&&!visible&&retentionMs>=0)idle.restart()
        else idle.stop()
    }
    function call(method,...args){
        const surface=ensure()
        if(!surface)return
        const result=surface[method](...args)
        schedule()
        return result
    }
    function open(){return call("open")}
    function begin(...args){return call("begin",...args)}
    function launch(...args){return call("launch",...args)}
    function present(...args){return call("present",...args)}
    function close(){if(visible)item.close()}
    onVisibleChanged:schedule()
    property Timer idle:Timer{
        interval:Math.max(1,slot.retentionMs);repeat:false
        onTriggered:{
            if(!slot.item||slot.visible)return
            const surface=slot.item
            slot.releasing(surface)
            slot.item=null
            surface.destroy()
        }
    }
}
