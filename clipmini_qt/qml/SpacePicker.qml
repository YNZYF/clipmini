import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
GlassButton {
    id:picker
    required property var host
    implicitHeight:31
    text:(backend.tools.space||"默认空间").slice(0,9)+"  ⌄"
    onClicked:menu.open()
    Menu {
        id:menu;y:picker.height;width:200
        Instantiator{
            model:backend.tools.spaces
            delegate:MenuItem{
                required property string modelData
                text:(modelData===backend.tools.space?"✓  ":"")+ (modelData||"默认空间")
                onTriggered:if(backend.tools.switchSpace(modelData,backend.kind))picker.host.section="workspace"
            }
            onObjectAdded:(i,item)=>menu.insertItem(i,item)
            onObjectRemoved:(i,item)=>menu.removeItem(item)
        }
        MenuSeparator{}
        MenuItem{text:"＋ 新建工作空间";onTriggered:{name.clear();warning.text="";dialog.open();name.forceActiveFocus()}}
    }
    Popup{
        id:dialog;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;width:310;padding:18
        background:Rectangle{radius:18;color:Theme.sheet;border.color:Theme.stroke}
        ColumnLayout{
            width:dialog.availableWidth
            Label{text:"新建工作空间";font.bold:true;font.pixelSize:18;color:Theme.ink}
            Label{text:"自动创建记录和待办两页。分组仅存本机，\n页面沿用同步设置，全局搜索跨空间。";color:Theme.secondary}
            GlassField{id:name;maximumLength:24;Layout.fillWidth:true;placeholderText:"工作、个人或项目名";onAccepted:create.clicked()}
            Label{id:warning;color:Theme.warning;visible:!!text}
            GlassButton{id:create;text:"创建并切换";accent:true;Layout.fillWidth:true;onClicked:{
                if(!backend.tools.createSpace(name.text)){warning.text="请检查名称是否重复或无法保存";return}
                dialog.close();picker.host.section="workspace"
            }}
        }
    }
}
