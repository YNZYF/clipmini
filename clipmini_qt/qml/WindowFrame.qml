import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Item{
    id:frame
    required property var host
    anchors.fill:parent
    z:30
    function toggle(){if(host.visibility===Window.Maximized)host.showNormal();else host.showMaximized()}
    RowLayout{
        anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top
        anchors.leftMargin:22;anchors.topMargin:6;anchors.rightMargin:10;height:32;spacing:7
        Repeater{
            model:["#ff625a","#ffbd44","#32c65b"]
            Item{
                required property string modelData
                required property int index
                implicitWidth:21;implicitHeight:26
                Rectangle{
                    anchors.centerIn:parent;width:15;height:15;radius:8;color:modelData
                    Label{visible:hit.containsMouse;anchors.centerIn:parent;color:"#582a26";font.bold:true;font.pixelSize:12;text:["×","−","+"][index]}
                }
                MouseArea{
                    id:hit;anchors.fill:parent;hoverEnabled:true
                    objectName:"windowControl"+index
                    onClicked:{if(index===0)frame.host.close();else if(index===1)frame.host.showMinimized();else frame.toggle()}
                    ToolTip.visible:containsMouse;ToolTip.delay:500
                    ToolTip.text:[backend.tools.prefs.enabled?"收起到悬浮窗":"退出","最小化","最大化或还原"][index]
                }
            }
        }
        Item{
            Layout.fillWidth:true;Layout.fillHeight:true
            Label{anchors.centerIn:parent;text:"Lenny  ·  轻记";font.letterSpacing:1.3;color:Theme.secondary;font.pixelSize:12}
            TapHandler{onDoubleTapped:frame.toggle()}
            DragHandler{target:null;onActiveChanged:if(active)frame.host.startSystemMove()}
        }
    }
    Repeater{
        model:[Qt.LeftEdge,Qt.RightEdge,Qt.TopEdge,Qt.BottomEdge,Qt.LeftEdge|Qt.TopEdge,Qt.TopEdge|Qt.RightEdge,Qt.LeftEdge|Qt.BottomEdge,Qt.RightEdge|Qt.BottomEdge]
        MouseArea{
            required property int modelData
            property bool horizontal:!!(modelData & (Qt.LeftEdge|Qt.RightEdge))
            property bool vertical:!!(modelData & (Qt.TopEdge|Qt.BottomEdge))
            visible:frame.host.visibility!==Window.Maximized
            width:horizontal?(vertical?10:5):frame.width;height:vertical?(horizontal?10:5):frame.height
            x:modelData&Qt.RightEdge?frame.width-width:0;y:modelData&Qt.BottomEdge?frame.height-height:0
            cursorShape:!horizontal?Qt.SizeVerCursor:!vertical?Qt.SizeHorCursor:x>0===(y>0)?Qt.SizeFDiagCursor:Qt.SizeBDiagCursor
            onPressed:frame.host.startSystemResize(modelData)
        }
    }
}
