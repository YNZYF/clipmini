import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id:desk
    objectName:"deskChat"
    transientParent:null
    width:456;height:620
    flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color:"transparent"
    title:"轻延 · AI 对话"
    palette.window:Theme.sheet
    palette.base:Theme.field
    palette.text:Theme.ink
    palette.windowText:Theme.ink
    palette.buttonText:Theme.ink
    palette.button:Theme.sheet
    palette.placeholderText:Theme.hint
    function launch(value,translate,kind){
        if(sheet.visible){showNormal();raise();requestActivate();return}
        if(backend.assistant.panelOpen || backend.assistant.busy){
            backend.tools.message("请先关闭当前 AI 面板")
            return
        }
        let a=backend.tools.screenAt(-99999,0)
        width=Math.min(456,a.w);height=Math.min(620,a.h)
        x=a.x+Math.round((a.w-width)/2);y=a.y+Math.round((a.h-height)/2)
        showNormal();raise();requestActivate()
        sheet.begin(value,kind===undefined?(translate?8:12):kind,(kind===11||kind===10)?"region":"")
        if(translate && !value)sheet.error="没有读到选区，请复制文字后粘贴。"
    }
    onClosing:event=>{event.accepted=false;sheet.close();hide()}
    Rectangle{anchors.fill:parent;color:Theme.sheet;radius:26;antialiasing:true;border.color:Theme.stroke}
    RowLayout{
        anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top
        anchors.margins:8;height:31
        Label{
            Layout.fillWidth:true;Layout.fillHeight:true;text:"   ⠿   轻延   /   AI 对话";color:Theme.secondary;verticalAlignment:Text.AlignVCenter
            MouseArea{anchors.fill:parent;cursorShape:Qt.OpenHandCursor;onPressed:desk.startSystemMove()}
        }
        GlassButton{text:"最小化";implicitHeight:30;onClicked:desk.showMinimized()}
    }
    AssistantSheet{
        id:sheet;detached:true;fromClips:true
        onClosed:desk.hide()
    }
}
