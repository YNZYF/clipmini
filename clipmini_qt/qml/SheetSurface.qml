import QtQuick
Rectangle {
    id:sheetSurface
    readonly property var localColors:Theme.forWindow(Window.window)
    antialiasing:true
    radius:21
    color:sheetSurface.localColors.sheet
    border.color:sheetSurface.localColors.outline
    Rectangle{
        anchors.fill:parent;anchors.margins:1;radius:parent.radius-1
        color:"transparent";border.color:sheetSurface.localColors.stroke
    }
    Rectangle{
        anchors.top:parent.top;anchors.horizontalCenter:parent.horizontalCenter
        width:Math.min(95,parent.width*.28);height:2;radius:1
        gradient:Gradient{
            orientation:Gradient.Horizontal
            GradientStop{position:0;color:"transparent"}
            GradientStop{position:.5;color:sheetSurface.localColors.ring}
            GradientStop{position:1;color:"transparent"}
        }
    }
}
