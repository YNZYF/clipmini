import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: floating
    property var mainWindow
    property bool expanded: true
    property bool pinned: false
    property int panelWidth: 410
    property int panelHeight: 530
    property int rightEdge: Screen.virtualX + Screen.desktopAvailableWidth
    property int yAnchor: Screen.virtualY + 85
    property bool userMoving: false
    visible: false
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    width: expanded ? panelWidth : 58
    height: expanded ? panelHeight : 36
    Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on height { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    x: rightEdge-width
    y: yAnchor
    objectName: "floatingWindow"
    function showPanel() {
        expanded=true; show(); requestActivate()
    }
    function showMain() {
        if (!backend.flush()) return
        editor.resetForm()
        floating.hide()
        mainWindow.show(); mainWindow.raise(); mainWindow.requestActivate()
    }
    function collapse() {
        if (pinned || editor.taskFormOpen || !backend.flush()) return
        expanded=false
    }
    onVisibleChanged: if(!visible) reveal.stop()
    onClosing: function(close) { close.accepted=false; if (backend.flush()) { editor.resetForm(); pinned=false; expanded=false } }
    Rectangle {
        anchors.fill: parent
        clip: true
        radius: expanded?20:13
        border.width: 1
        border.color:"#f5ffffff"
        gradient: Gradient {
            GradientStop {position:0;color:"#f4e7f4ff"}
            GradientStop {position:1;color:"#f0e7e7f5"}
        }
        HoverHandler { id:hover }
        Timer {
            interval: 1500
            repeat: true
            running: floating.visible && floating.expanded && !floating.pinned
            onTriggered: if(!hover.hovered && !floating.active && !editor.taskFormOpen) floating.collapse()
        }
        MouseArea {
            anchors.fill: parent
            enabled:!floating.expanded
            hoverEnabled:true
            onEntered: reveal.restart()
            onExited:reveal.stop()
            onClicked:floating.showPanel()
            Timer { id:reveal; interval:220; onTriggered:floating.showPanel() }
        }
        Label { anchors.centerIn:parent; visible:!floating.expanded; text:backend.kind==="notes"?"记录":"待办"; color:"#29435f"; font.bold:true; font.pixelSize:13 }
        ColumnLayout {
            visible:floating.expanded && floating.width>350 && floating.height>460
            opacity: visible ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 150 } }
            anchors.fill:parent
            anchors.margins:12
            spacing:8
            RowLayout {
                Layout.fillWidth:true
                Label {
                    text:"Lenny"; font.bold:true; font.pixelSize:15; color:"#29435f"; Layout.fillWidth:true
                    DragHandler {
                        target:null
                        property real startY
                        onActiveChanged: if(active) startY=floating.yAnchor
                        onTranslationChanged: if(active) floating.yAnchor=Math.max(Screen.virtualY,Math.min(Screen.virtualY+Screen.desktopAvailableHeight-floating.height,startY+translation.y))
                    }
                }
                GlassButton { text:floating.pinned?"已固定":"固定"; accent:floating.pinned; onClicked:floating.pinned=!floating.pinned }
                GlassButton { text:"主窗"; onClicked:floating.showMain() }
                GlassButton { text:"−"; onClicked:{editor.resetForm(); floating.pinned=false; floating.collapse()} }
            }
            PageBar { Layout.fillWidth:true; onChangedPage:editor.resetForm() }
            Editor { id:editor; compact:true; Layout.fillWidth:true; Layout.fillHeight:true }
            RowLayout {
                Label { text:backend.status; color:"#58718b"; font.pixelSize:11 }
                Item { Layout.fillWidth:true }
                Label { text:backend.syncStatus; color:"#58718b"; font.pixelSize:11 }
            }
        }
    }
}
