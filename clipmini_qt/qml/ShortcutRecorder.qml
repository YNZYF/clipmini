import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:root
    property bool mini:false
    property bool clip:false
    property bool spark:false
    property bool screenshot:false
    property string candidate:""
    property string feedback:""
    property bool failed:false
    property bool armed:false
    readonly property bool recording:armed && box.activeFocus && visible && Window.active
    function acceptKey(value) {
        failed=!value
        candidate=value
        feedback=value?"按回车或点「应用」保存":"组合无效或已保留，请换一组"
        if(value)armed=false
    }
    function reset(){
        armed=false;candidate="";feedback="";failed=false
    }
    function apply(){
        if(!candidate)return
        failed=!(spark?backend.services.sparkShortcut(candidate):screenshot?backend.services.screenshotShortcut(candidate):clip?backend.services.clipShortcut(candidate):mini?backend.services.miniShortcut(candidate):backend.services.shortcut(candidate))
        feedback=failed?"注册或保存失败，未更改原设置":"已应用 "+candidate
        if(!failed)candidate=""
        box.focus=false
    }
    onRecordingChanged:backend.services.setRecording(recording)
    onVisibleChanged:if(!visible)reset()
    Connections{target:backend.services;function onRecorded(value){if(root.recording)root.acceptKey(value)}}
    RowLayout{
        Label{text:root.spark?"灵机一动":root.screenshot?"截图快捷键":root.clip?"剪贴板快捷键":root.mini?"迷你窗快捷键":"唤起快捷键";Layout.fillWidth:true;color:Theme.ink}
        Rectangle{
            id:box;objectName:root.spark?"sparkShortcutRecorder":root.screenshot?"screenshotShortcutRecorder":root.clip?"clipShortcutRecorder":root.mini?"miniShortcutRecorder":"shortcutRecorder";activeFocusOnTab:true
            Layout.preferredWidth:174;implicitHeight:36;radius:12
            color:Theme.field;border.color:activeFocus?Theme.ring:Theme.stroke
            Accessible.role:Accessible.Button;Accessible.name:root.spark?"录入收集快捷键":root.screenshot?"录入截图快捷键":root.clip?"录入剪贴板快捷键":root.mini?"录入迷你窗快捷键":"录入唤起快捷键"
            onActiveFocusChanged:root.armed=activeFocus
            Label{
                objectName:root.spark?"sparkShortcutValue":root.screenshot?"screenshotShortcutValue":root.clip?"clipShortcutValue":root.mini?"miniShortcutValue":"shortcutValue";anchors.centerIn:parent;color:Theme.accent
                text:root.recording?"请按组合键…":(root.candidate||(root.spark?backend.services.sparkHotkey:root.screenshot?backend.services.screenshotHotkey:root.clip?backend.services.clipHotkey:root.mini?backend.services.miniHotkey:backend.services.hotkey)).replace("Meta+","Win+")
            }
            MouseArea{anchors.fill:parent;cursorShape:Qt.PointingHandCursor
                onClicked:{root.reset();box.forceActiveFocus();root.armed=true}}
            Keys.onShortcutOverride:e=>{if(e.key!==Qt.Key_Tab && e.key!==Qt.Key_Backtab && !(e.key===Qt.Key_F4 && e.modifiers===Qt.AltModifier))e.accepted=true}
            Keys.onPressed:e=>{
                if(e.key===Qt.Key_Tab || e.key===Qt.Key_Backtab || (e.key===Qt.Key_F4 && e.modifiers===Qt.AltModifier))return
                e.accepted=true
                if(e.isAutoRepeat)return
                if(e.key===Qt.Key_Escape){root.reset();focus=false;return}
                if(e.key===Qt.Key_Return || e.key===Qt.Key_Enter){root.apply();return}
                if([Qt.Key_Control,Qt.Key_Shift,Qt.Key_Alt,Qt.Key_Meta,Qt.Key_AltGr].includes(e.key))return
                root.acceptKey(backend.services.keyName(e.key,e.modifiers))
            }
        }
        GlassButton{objectName:root.spark?"sparkApplyShortcut":root.screenshot?"screenshotApplyShortcut":root.clip?"clipApplyShortcut":root.mini?"miniApplyShortcut":"applyShortcut";text:"应用";accent:true;enabled:!!root.candidate;onClicked:root.apply()}
    }
    Label{Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:root.failed || (root.screenshot && backend.services.screenshotUnavailable) || (root.clip && backend.services.clipUnavailable) || (root.mini && backend.services.miniUnavailable)?Theme.warning:Theme.secondary
        text:root.feedback||(root.spark?(backend.services.sparkUnavailable?'已占用，请更换组合键':'选中后按一次自动收集，无需粘贴。部分应用会更新剪贴板。'):root.screenshot?(backend.services.screenshotUnavailable?"截图快捷键已占用，请重新录入。":"在任何窗口按快捷键开始截图。默认 Ctrl+Alt+S。"):root.clip?(backend.services.clipUnavailable?"已被占用，请更换组合键":"在输入框中按快捷键，点一条直接粘贴。再按一次收起。"):root.mini?(backend.services.miniUnavailable?"此快捷键已被占用，请重新录入。":"按一次展开迷你窗，再按一次收至屏幕边缘。"):"点击上方按键框，再按修饰键和字母、数字、空格或功能键（F12 除外）。Esc 取消。")}
}
