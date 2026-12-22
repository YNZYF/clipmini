import QtQuick
import QtQuick.Controls
Menu{
    // The Basic style cannot infer a width from a custom MenuItem background.
    implicitWidth:216
    margins:8
    y:parent ? parent.height + 4 : 0
    padding:6
    transformOrigin:Item.Top
    enter:Transition{
        NumberAnimation{property:"opacity";from:.35;to:1;duration:Theme.motion?105:0;easing.type:Easing.OutCubic}
        NumberAnimation{property:"scale";from:.945;to:1;duration:Theme.motion?155:0;easing.type:Easing.OutBack;easing.overshoot:.8}
    }
    exit:Transition{
        NumberAnimation{property:"opacity";to:0;duration:Theme.motion?75:0}
    }
    background:SheetSurface{radius:15}
    palette.windowText:Theme.ink
    palette.text:Theme.ink
    palette.highlight:Theme.selected
    palette.highlightedText:"white"
}
