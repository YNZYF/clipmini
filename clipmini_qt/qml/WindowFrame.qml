import QtQuick
import QtQuick.Controls
Item{
    id:frame
    required property var host
    anchors.fill:parent
    z:30
    function toggle(){if(host.visibility===Window.Maximized)host.showNormal();else host.showMaximized()}
    Item {
        id: titleBar
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.topMargin: 6
        height: 32
        SpacePicker {
            id: picker
            objectName: "mainSpacePicker"
            host: frame.host
            anchors.left: parent.left
            anchors.leftMargin: 15
            anchors.verticalCenter: parent.verticalCenter
        }
        Label {
            anchors.centerIn: parent
            text: "轻延"
            font.letterSpacing: 1.3
            color: Theme.secondary
            font.pixelSize: 12
        }
        Item {
            objectName: "mainTitleDrag"
            anchors.left: picker.right
            anchors.right: controls.left
            height: parent.height
            TapHandler { onDoubleTapped: frame.toggle() }
            DragHandler { target: null; onActiveChanged: if (active) frame.host.startSystemMove() }
        }
        Row {
            id: controls
            anchors.right: parent.right
            anchors.rightMargin: 15
            anchors.verticalCenter: parent.verticalCenter
            spacing: 7
            Repeater {
                // Keep the existing control IDs while using Windows caption order.
                model: [
                    { key: 1, tint: "#ffbd44", symbol: "−", hint: "最小化" },
                    { key: 2, tint: "#32c65b", symbol: "+", hint: "最大化或还原" },
                    { key: 0, tint: "#ff625a", symbol: "×", hint: "展开悬浮窗" }
                ]
                Item {
                    required property var modelData
                    width: 21
                    height: 26
                    Rectangle {
                        anchors.centerIn: parent
                        width: 15; height: 15; radius: 8
                        color: modelData.tint
                        Label {
                            visible: hit.containsMouse
                            anchors.centerIn: parent
                            color: "#582a26"
                            font.bold: true
                            font.pixelSize: 12
                            text: modelData.symbol
                        }
                    }
                    MouseArea {
                        id: hit
                        anchors.fill: parent
                        hoverEnabled: true
                        objectName: "windowControl" + modelData.key
                        onClicked: {
                            if (modelData.key === 1) frame.host.showMinimized()
                            else if (modelData.key === 2) frame.toggle()
                            else frame.host.close()
                        }
                        ToolTip.visible: containsMouse
                        ToolTip.delay: 500
                        ToolTip.text: modelData.hint
                    }
                }
            }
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
