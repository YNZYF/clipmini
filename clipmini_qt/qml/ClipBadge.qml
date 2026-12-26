import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Rectangle{
    required property var sourceRow
    property bool small:false
    readonly property bool link:/^https?:/i.test(sourceRow.text)
    Layout.preferredWidth:small?28:34;Layout.preferredHeight:small?28:34
    radius:10
    color:Theme.dark?Theme.hoverTint:link?"#d9efed":sourceRow.pinned?"#fae8c5":"#e3ebfa"
    Label{anchors.centerIn:parent;color:Theme.dark?Theme.ink:link?"#14645f":sourceRow.pinned?"#825721":"#315d98"
        text:sourceRow.pinned?"置顶":link?"链接":sourceRow.category==="文字"?"Aa":sourceRow.category.slice(0,2)
        font.pixelSize:small?10:11;font.bold:true}
}