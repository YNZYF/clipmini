import QtQuick
import QtQuick.Controls
import "ActionIcons.js" as ActionIcons
MenuItem{
    id:actionRow
    readonly property var localColors:Theme.forWindow(Window.window)
    implicitHeight:38
    topInset:2;bottomInset:2
    readonly property string badgeKind:ActionIcons.kindFor(text,"",false)
    leftPadding:badgeKind?38:12;rightPadding:12
    ActionBadge{kind:actionRow.badgeKind;available:actionRow.enabled;visible:!!kind
        width:20;height:20;anchors.left:parent.left;anchors.leftMargin:10;anchors.verticalCenter:parent.verticalCenter
        opacity:(available?1:.43)*(.46+.54*actionRow.rowPhase)
        transform:Translate{x:Theme.motion?10*(1-actionRow.rowPhase):0}
    }
    readonly property bool shared:!!menu&&menu.slidingHighlight===true
    readonly property real rowPhase:shared?Math.max(0,Math.min(1,menu.entrance*1.9-Math.min(7,menu.rowNumber(actionRow))*.105)):1
    contentItem:Text{
        text:actionRow.text;textFormat:Text.PlainText
        color:actionRow.highlighted?(!actionRow.shared||Math.abs(menu.highlightY-(menu.padding+actionRow.y-(menu.contentItem.contentY||0)+2))<actionRow.height*.52?"white":actionRow.localColors.accent):actionRow.enabled?actionRow.localColors.ink:actionRow.localColors.hint
        opacity:.46+.54*actionRow.rowPhase
        transform:Translate{x:Theme.motion?10*(1-actionRow.rowPhase):0}
        verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight;font.pixelSize:14
    }
    background:Rectangle{radius:10;color:actionRow.highlighted?(actionRow.shared?"transparent":actionRow.localColors.selected):actionRow.shared?"transparent":actionRow.enabled?actionRow.localColors.button:actionRow.localColors.disabledButton}
}
