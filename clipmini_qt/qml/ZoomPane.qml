import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Scale the logical content viewport, not the window or the navigation chrome.
// Inverse layout dimensions keep text wrapping, lists and controls scrollable.
Item {
    id:pane
    required property string section
    default property alias contents:layout.data
    readonly property int percent:backend.tools.sectionZooms[section]||100
    readonly property real factor:percent/100
    property bool ready:false
    property bool noticeOpen:false
    clip:true
    function showFeedback(){
        noticeOpen=true
        feedback.restart()
    }
    function hideFeedback(){
        noticeOpen=false
        feedback.stop()
    }
    onSectionChanged:hideFeedback()
    onVisibleChanged:if(!visible)hideFeedback()
    onPercentChanged:if(ready&&visible)showFeedback()
    Component.onCompleted:{backend.tools.registerZoomPane(pane);ready=true}
    Item {
        id:scaled
        objectName:"sectionZoomContent"
        width:pane.width/pane.factor
        height:pane.height/pane.factor
        scale:pane.factor
        transformOrigin:Item.TopLeft
        ColumnLayout{id:layout;anchors.fill:parent;spacing:0}
    }
    Timer{id:feedback;interval:1900;onTriggered:pane.noticeOpen=false}
    Loader{
        id:zoomNotice;z:100;active:pane.visible&&pane.noticeOpen
        anchors.right:parent.right;anchors.bottom:parent.bottom
        anchors.margins:8;width:140;height:34
        sourceComponent:Component{
            SheetSurface{
                radius:12
                RowLayout{
                    anchors.fill:parent;anchors.margins:3;spacing:3
                    Item{Layout.fillWidth:true;implicitHeight:28
                        RollingNumber{objectName:"zoomRollingNumber";anchors.centerIn:parent;value:pane.percent;ink:Theme.accent;bold:true;pixelSize:16}}
                    GlassButton{text:"重置";quiet:true;implicitHeight:27;onClicked:{backend.tools.setSectionZoom(pane.section,100);pane.showFeedback()}}
                }
            }
        }
    }
}
