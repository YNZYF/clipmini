import QtQuick
import QtQuick.Controls
ComboBox {
    id: control
    readonly property var localColors:Theme.forWindow(Window.window)
    implicitHeight:36
    popup:Popup{
        y:control.height+4
        width:Math.max(118,control.width)
        padding:6
        implicitHeight:Math.min(contentItem.implicitHeight+12,Math.max(108,control.Window.height-36),290)
        margins:8
        background:SheetSurface{radius:14}
        contentItem:ListView{
            clip:true;implicitHeight:contentHeight;model:control.popup.visible?control.delegateModel:null
            currentIndex:control.highlightedIndex
            highlightMoveDuration:Theme.motion?200:0
            highlight:Rectangle{color:control.localColors.selected;radius:9;antialiasing:true}
            ScrollBar.vertical:ScrollBar{}
        }
    }
    delegate:ItemDelegate{
        id:option
        required property int index
        objectName:"glassChoiceOption-"+index
        Accessible.name:control.textAt(index)
        width:control.popup.availableWidth
        implicitHeight:38
        topInset:2;bottomInset:2
        highlighted:control.highlightedIndex===index
        contentItem:Text{
            text:(control.currentIndex===option.index?"✓  ":"    ")+control.textAt(option.index)
            textFormat:Text.PlainText;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight
            color:option.highlighted?"white":control.currentIndex===option.index?control.localColors.accent:control.localColors.ink
        }
        background:Rectangle{radius:9;color:"transparent"}
    }
    background:Rectangle {
        radius:Theme.radius
        color:control.down?control.localColors.hover:control.localColors.button
        border.color:control.visualFocus?control.localColors.ring:control.localColors.outline
    }
    indicator:ActionBadge{
        x:control.width-25;anchors.verticalCenter:parent.verticalCenter
        width:17;height:17;kind:"down";available:control.enabled
        rotation:control.popup.visible?180:0
        Behavior on rotation {enabled:Theme.motion;NumberAnimation{duration:Theme.duration}}
    }
    contentItem:Text{
        text:control.displayText;verticalAlignment:Text.AlignVCenter
        leftPadding:12;rightPadding:26;elide:Text.ElideRight;color:control.localColors.ink;font.pixelSize:13
    }
}
