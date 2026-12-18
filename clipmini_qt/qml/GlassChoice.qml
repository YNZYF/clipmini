import QtQuick
import QtQuick.Controls
ComboBox {
    id: control
    implicitHeight:36
    background:Rectangle {
        radius:13
        color:control.down?"#e6ffffff":"#bfffffff"
        border.color:control.visualFocus?"#397bdf":"#e6ffffff"
    }
    indicator:Text{
        x:control.width-24;anchors.verticalCenter:parent.verticalCenter
        text:"⌄";color:"#285582";font.pixelSize:17
        rotation:control.popup.visible?180:0
        Behavior on rotation {NumberAnimation{duration:150}}
    }
    contentItem:Text{
        text:control.displayText;verticalAlignment:Text.AlignVCenter
        leftPadding:12;rightPadding:26;elide:Text.ElideRight;color:"#203c58";font.pixelSize:13
    }
}
