import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GlassButton {
    id:trigger
    default property alias tools:group.data
    property string label:"更多操作"
    property bool preserveExternalFocus:false
    readonly property bool opened:tray.visible
    property int columns:2
    property int cell:110
    text:opened?"收起":"工具"
    font.pixelSize:13
    font.letterSpacing:0
    padding:5
    implicitWidth:48
    implicitHeight:30
    focusPolicy:Qt.NoFocus
    accent:opened
    Accessible.name:label
    ToolTip.visible:hovered&&!opened
    ToolTip.text:label+" · 点击展开"
    onClicked:if(opened)tray.close();else tray.open()
    onEnabledChanged:if(!enabled&&tray)tray.close()
    onVisibleChanged:if(!visible&&tray)tray.close()
    property Popup shelf:Popup{
        id:tray
        parent:Overlay.overlay
        padding:10
        margins:6
        modal:true
        dim:false
        focus:!trigger.preserveExternalFocus
        width:Math.min(parent.width-12,20+trigger.columns*(trigger.cell+5)-5)
        height:Math.min(parent.height-12,20+group.implicitHeight)
        onAboutToShow:{
            opening=Theme.motion?0:1;fan.restart()
            let p=trigger.mapToItem(parent,trigger.width,trigger.height)
            x=Math.max(6,Math.min(parent.width-width-6,p.x-width))
            y=p.y+height+10<=parent.height?p.y+5:Math.max(6,p.y-trigger.height-height-5)
        }
        property real opening:1
        onOpened:if(!Theme.motion)opening=1
        NumberAnimation{id:fan;target:tray;property:"opening";from:0;to:1;duration:Theme.motion?360:0;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.menuCurve}
        function dismiss(){tray.close()}
        background:SheetSurface{radius:17}
        enter:Transition{
            NumberAnimation{property:"opacity";from:.4;to:1;duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}
        }
        contentItem:Flickable{
            clip:true;contentHeight:group.implicitHeight
            boundsBehavior:Flickable.StopAtBounds
            GridLayout{
                id:group;enabled:trigger.enabled;width:parent.width;columns:trigger.columns
                columnSpacing:5;rowSpacing:5;
                property var wired:[]
                function wire(){
                    for(let action of children)if(action.clicked){action.Layout.fillWidth=true;if(wired&&!wired.includes(action)){action.clicked.connect(tray.dismiss);wired=wired.concat([action])}}
                }
                onChildrenChanged:wire()
                Component.onCompleted:wire()
                opacity:.45+.55*tray.opening
            }
            ScrollBar.vertical:ScrollBar{}
        }
    }
}
