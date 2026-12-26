import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

Popup {
    id:finder
    objectName:"universalFinder"
    required property var host
    parent:Overlay.overlay
    anchors.centerIn:parent
    width:Math.min(696,parent.width-16)
    height:Math.min(548,parent.height-22)
    modal:true
    focus:true
    padding:width<460?12:18
    background:SheetSurface{radius:19}
    function show(kind="",key=""){
        if(!host.prepareFind())return
        open()
        results.start(kind,key)
    }
    Connections{
        target:backend.tools
        function onRelatedRequested(kind,key){
            if(finder.host.visible&&finder.host.active)finder.show(kind,key)
        }
    }
    onClosed:results.resetSearch()
    ColumnLayout{
        anchors.fill:parent
        spacing:9
        RowLayout{
            Layout.fillWidth:true
            Label{Layout.fillWidth:true;color:Theme.ink;font.pixelSize:17;font.bold:true
                text:results.related?results.relatedKind+"的关联内容":"全局搜索"}
            GlassButton{visible:results.related;text:"全部搜索";quiet:true;onClicked:results.start("","")}
            GlassButton{text:"×";font.pixelSize:19;quiet:true;Accessible.name:"关闭";implicitWidth:32;implicitHeight:30;onClicked:finder.close()}
        }
        Organizer{
            id:results
            section:"全局搜索"
            Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0;Layout.minimumHeight:0
            onNavigate:(kind,key)=>{finder.close();finder.host.openResult(kind,key)}
        }
    }
}
