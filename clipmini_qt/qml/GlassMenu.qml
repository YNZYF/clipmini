import QtQuick
import QtQuick.Controls
Menu{
    id:menu
    implicitWidth:216
    margins:8
    y:parent ? parent.height + 4 : 0
    padding:6
    transformOrigin:Item.Top
    property real entrance:1
    readonly property bool slidingHighlight:true
    readonly property real highlightY:highlight.y
    readonly property real highlightHeight:highlight.height
    function rowNumber(item){for(let i=0;i<count;i++)if(itemAt(i)===item)return i;return 0}
    onAboutToShow:{entrance=Theme.motion?0:1;reveal.restart()}
    Connections{target:Theme;function onMotionChanged(){if(!Theme.motion){reveal.stop();menu.entrance=1}}}
    NumberAnimation{id:reveal;target:menu;property:"entrance";to:1;duration:Theme.motion?340:0;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.menuCurve}
    enter:Transition{NumberAnimation{property:"opacity";from:.43;to:1;duration:Theme.pageTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.menuCurve}}
    exit:Transition{NumberAnimation{property:"opacity";to:0;duration:Theme.pressTime}}
    background:SheetSurface{
        radius:15
        Rectangle{
            id:highlight;objectName:"menuGlidingHighlight"
            readonly property var selected:menu.currentIndex>=0?menu.itemAt(menu.currentIndex):null
            visible:!!selected
            x:menu.padding;y:menu.padding+(selected?selected.y:0)-(menu.contentItem&&menu.contentItem.contentY?menu.contentItem.contentY:0)+2
            width:parent.width-2*menu.padding;height:selected?Math.max(1,selected.height-4):0
            color:Theme.selected;radius:10;antialiasing:true
            gradient:Gradient{GradientStop{position:0;color:Qt.lighter(Theme.selected,1.20)}GradientStop{position:1;color:Theme.selected}}
            Behavior on y{enabled:Theme.motion&&menu.opened;SpringAnimation{spring:4.5;damping:.35;epsilon:.3}}
            Behavior on height{enabled:Theme.motion&&menu.opened;NumberAnimation{duration:Theme.feedback}}
        }
    }
    palette.windowText:Theme.ink
    palette.text:Theme.ink
    palette.highlight:Theme.selected
    palette.highlightedText:"white"
}
