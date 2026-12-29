import QtQuick
Translate {
    id:shift
    required property var rail
    readonly property var board:rail.orderBoard
    readonly property point distance:board?board.displacement(rail.rowIndex):Qt.point(0,0)
    readonly property bool animate:!!board&&!!board.owner&&Theme.motion&&(!rail.moving||board.settling)
    x:distance.x;y:distance.y
    Behavior on x{enabled:shift.animate;NumberAnimation{duration:Theme.reorderTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
    Behavior on y{enabled:shift.animate;NumberAnimation{duration:Theme.reorderTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}
}