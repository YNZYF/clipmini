import QtQuick

// Paint-only timeline. Geometry comes from the editor's native QTextDocument;
// it neither captures a pointer nor changes text, cursor/IME or sort positions.
Item {
    id:mark
    readonly property var localColors:Theme.forWindow(Window.window)
    required property real inset
    required property real rowGap
    property bool first:false
    property bool last:false
    property bool current:false
    property bool lifted:false
    property bool bookmark:false
    readonly property real head:Math.min(7,Math.max(3,height/4))
    // Override these with the next actual QTextDocument position when it
    // is available (the visual gap includes font line spacing, too).
    property real lineTop:first?head:-rowGap/2
    property real lineEnd:last?head:height+rowGap/2
    Rectangle {
        objectName:"recordTrackSelected"
        visible:mark.current&&!mark.lifted
        x:mark.bookmark?1:Math.max(8,mark.inset-3);y:-Math.min(3,mark.rowGap*.32)
        width:Math.max(0,parent.width-x-2)
        height:parent.height+2*Math.min(3,mark.rowGap*.32)
        radius:6;color:mark.localColors.highlight
    }
    Rectangle {
        objectName:"recordTrackRail"
        visible:!mark.lifted&&mark.lineEnd>mark.lineTop
        x:2;y:mark.lineTop;width:1.5;height:Math.max(0,mark.lineEnd-mark.lineTop)
        color:Theme.dark?"#68879d":"#a5b9cc"
    }
    Rectangle {
        objectName:"recordTrackDot"
        x:0;y:mark.head-3;width:6;height:6;radius:3
        color:mark.current||mark.lifted?mark.localColors.accent:mark.localColors.hint
    }
}
