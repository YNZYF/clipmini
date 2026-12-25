import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id:bar
    objectName:"captureBar"
    transientParent:null
    flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    color:"transparent";width:318;height:54
    visible:false
    property bool suppress:false
    property bool photo:false
    property string captured:""
    signal chosen(int mode,string value)
    function dismiss(){
        hide()
        expire.stop()
        captured=""
    }
    function present(image,value,area){
        if(suppress || backend.assistant.busy || backend.assistant.panelOpen || backend.paused)return
        photo=image
        captured=value
        x=Math.max(area.x,Math.min(area.x+area.w-width,area.cx-width/2))
        y=area.cy+height+22<=area.y+area.h?Math.max(area.y,area.cy+16):area.y+area.h-height-8
        arrival.play(true,true)
        show()
        expire.restart()
    }
    function pick(mode){
        let value=captured
        dismiss()
        if(!backend.assistant.busy && !backend.assistant.panelOpen && value)chosen(mode,value)
    }
    Connections{
        target:backend
        function onOfferAI(image,value,area){bar.present(image,value,area)}
        function onChanged(){
            if(bar.visible && (backend.paused || !(bar.photo?backend.tools.prefs.image_bar:backend.tools.prefs.text_bar)))bar.dismiss()
        }
    }
    Connections{
        target:backend.assistant
        function onPanelOpenChanged(){if(backend.assistant.panelOpen)bar.dismiss()}
    }
    Timer{id:expire;interval:6500;onTriggered:if(over.hovered)restart();else bar.dismiss()}
    RevealMotion{id:arrival;enterTime:Theme.slide;elastic:true}
    WindowCorners{host:bar;radius:27}
    FrostPane{
        anchors.centerIn:parent;radius:height/2;clip:true
        width:82+(bar.width-82)*arrival.amount;height:36+18*arrival.amount
        HoverHandler{id:over}
        RowLayout{
            anchors.centerIn:parent;width:bar.width-16;height:38;spacing:5;opacity:arrival.amount
            GlassButton{objectName:"capturePrimary";Layout.fillWidth:true;text:bar.photo?"提取文字":"译为中文";accent:true;onClicked:bar.pick(bar.photo?11:8)}
            GlassButton{Layout.fillWidth:true;text:bar.photo?"图片识别":"智利西语";onClicked:bar.pick(bar.photo?10:7)}
            GlassButton{text:"关闭";onClicked:bar.dismiss()}
        }
    }
}
