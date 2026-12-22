import QtQuick
import QtQuick.Controls
Menu{
    // The Basic style cannot infer a width from a custom MenuItem background.
    implicitWidth:216
    margins:8
    y:parent ? parent.height + 4 : 0
    padding:6
    background:SheetSurface{radius:15}
    palette.windowText:Theme.ink
    palette.text:Theme.ink
    palette.highlight:Theme.selected
    palette.highlightedText:"white"
}
