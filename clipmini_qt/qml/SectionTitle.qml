import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
RowLayout{
    id:heading
    property alias text:label.text
    property string number:""
    Layout.fillWidth:true
    spacing:9
    Label{visible:!!heading.number;text:heading.number;color:Theme.accent;font.pixelSize:12;font.bold:true;font.family:"Consolas"}
    Label{id:label;font.pixelSize:16;font.weight:Font.DemiBold;color:Theme.ink;elide:Text.ElideRight}
    Rectangle{Layout.fillWidth:true;height:1;color:Theme.divider}
}
