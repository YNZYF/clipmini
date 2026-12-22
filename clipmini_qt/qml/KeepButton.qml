import QtQuick
import QtQuick.Controls
GlassButton{
    id:save
    required property string value
    property bool compact:false
    readonly property bool stored:{
        let revision=backend.memory.revision
        return !!value && backend.memory.contains(value)
    }
    signal result(bool ok)
    objectName:"keepClip"
    text:compact?(stored?"★":"☆"):(stored?"已收藏":"收藏")
    Accessible.name:stored?"已收藏到记忆窗格":"收藏到记忆窗格"
    ToolTip.visible:hovered
    ToolTip.delay:450
    ToolTip.text:Accessible.name
    font.pixelSize:compact?19:13
    tone:GlassButton.Save
    enabled:!stored
    implicitHeight:compact?32:36
    padding:compact?5:8
    onClicked:result(backend.memory.collect(value))
}
