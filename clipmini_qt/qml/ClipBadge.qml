import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Rectangle{
    id:clipBadge
    readonly property var localColors:Theme.forWindow(Window.window)
    required property var sourceRow
    property bool small:false
    readonly property bool link:sourceRow.category==="链接"
    Layout.preferredWidth:small?28:34;Layout.preferredHeight:small?28:34
    radius:10
    color:Theme.dark?clipBadge.localColors.hoverTint:link?"#d9efed":sourceRow.pinned?"#fae8c5":"#e3ebfa"
    Label{anchors.centerIn:parent;color:Theme.dark?clipBadge.localColors.ink:link?"#14645f":sourceRow.pinned?"#825721":"#315d98"
        text:sourceRow.pinned?"置顶":link?"链接":sourceRow.category==="文字"?"Aa":sourceRow.category.slice(0,2)
        font.pixelSize:small?10:11;font.bold:true}
}