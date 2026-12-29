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
        NumberAnimation{property:"opacity";from:.35;to:1;duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}
        NumberAnimation{property:"scale";from:1;to:1;duration:0} // the menu hit boxes remain stable
    }
    exit:Transition{
        NumberAnimation{property:"opacity";to:0;duration:Theme.pressTime}
    }
    background:SheetSurface{radius:15}
    palette.windowText:Theme.ink
    palette.text:Theme.ink
    palette.highlight:Theme.selected
    palette.highlightedText:"white"
}
