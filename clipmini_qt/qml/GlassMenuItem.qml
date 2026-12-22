import QtQuick
import QtQuick.Controls
MenuItem{
    id:actionRow
    implicitHeight:38
    topInset:2;bottomInset:2
    horizontalPadding:12
    contentItem:Text{
        text:actionRow.text;textFormat:Text.PlainText
        color:actionRow.highlighted?"white":actionRow.enabled?Theme.ink:Theme.hint
        verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight;font.pixelSize:14
    }
    background:Rectangle{radius:10;color:actionRow.highlighted?Theme.selected:actionRow.enabled?Theme.button:Theme.disabledButton}
}
