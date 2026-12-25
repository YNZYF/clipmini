import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GlassButton {
    id:trigger
    default property alias tools:group.data
    property string label:"更多操作"
    readonly property bool opened:tray.visible
    property int columns:2
    property int cell:110
    text:"•••"
    font.pixelSize:13
    font.letterSpacing:1
    padding:5
    implicitWidth:38
    implicitHeight:30
    focusPolicy:Qt.NoFocus
    accent:opened
    Accessible.name:label
    ToolTip.visible:hovered&&!opened
    ToolTip.text:label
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
        focus:true
        width:Math.min(parent.width-12,20+trigger.columns*(trigger.cell+5)-5)
        height:Math.min(parent.height-12,20+group.implicitHeight)
        onAboutToShow:{
            let p=trigger.mapToItem(parent,trigger.width,trigger.height)
            x=Math.max(6,Math.min(parent.width-width-6,p.x-width))
            y=p.y+height+10<=parent.height?p.y+5:Math.max(6,p.y-trigger.height-height-5)
            for(let action of group.children){
                if(action.clicked){
                    action.clicked.disconnect(tray.dismiss)
                    action.clicked.connect(tray.dismiss)
                }
            }
        }
        function dismiss(){tray.close()}
        background:SheetSurface{radius:17}
        enter:Transition{
            NumberAnimation{property:"opacity";from:.4;to:1;duration:Theme.motion?100:0}
            NumberAnimation{property:"scale";from:.96;to:1;duration:Theme.motion?145:0;easing.type:Easing.OutCubic}
        }
        contentItem:Flickable{
            clip:true;contentHeight:group.implicitHeight
            boundsBehavior:Flickable.StopAtBounds
            GridLayout{
                id:group;enabled:trigger.enabled;width:parent.width;columns:trigger.columns
                columnSpacing:5;rowSpacing:5;
                onChildrenChanged:{for(let action of children)if(action.clicked)action.Layout.fillWidth=true}
            }
            ScrollBar.vertical:ScrollBar{}
        }
    }
}
