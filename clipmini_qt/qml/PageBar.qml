import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: bar
    property bool popupOpen: createPage.visible || addMenu.visible || pageChooser.popup.visible
    spacing: 5
    signal changedPage()
    signal detach(string key)
    signal requestAssistant()
    signal quickMenu()
    GlassChoice {
        id: pageChooser
        implicitHeight:36
        Layout.fillWidth: true
        model: backend.tools.spacePages
        textRole: "title"
        valueRole: "id"
        currentIndex: Math.max(0, model.findIndex(function(p){ return p.id === backend.pageId }))
        background: Rectangle { radius: 15; color: Theme.button; border.color:Theme.stroke }
        contentItem: Text {
            leftPadding: 14; rightPadding: 34
            text: pageChooser.displayText
            verticalAlignment: Text.AlignVCenter
            color: Theme.ink; font.pixelSize:15; font.bold:true; elide: Text.ElideRight
        }
        indicator: Text { x: parent.width - 26; anchors.verticalCenter: parent.verticalCenter; text:"⌄"; font.pixelSize:17; color:Theme.secondary }
        onActivated: { backend.selectPage(currentValue); bar.changedPage() }
    }
    GlassButton {text:"AI";objectName:"aiEntry";enabled:!backend.assistant.busy;onClicked:bar.requestAssistant()
        TapHandler{acceptedButtons:Qt.RightButton;onTapped:bar.quickMenu()}
    }
    GlassButton {
        text: "+"
        onClicked: addMenu.open()
        GlassMenu {
            id: addMenu
            GlassMenuItem { objectName:"detachPage";text:"独立悬浮此页";onTriggered:if(backend.flush())bar.detach(backend.pageId) }
            GlassMenuItem { text:"重命名"; enabled:!!backend.pageId && backend.pageId!=="@tasks"; onTriggered:{ createPage.kind="rename"; pageName.text=pageChooser.displayText; createPage.open() } }
            GlassMenuItem { text:"页面前移"; enabled:pageChooser.currentIndex>2; onTriggered:backend.tools.page("",-1) }
            GlassMenuItem { text:"页面后移"; enabled:pageChooser.currentIndex>=2 && pageChooser.currentIndex<pageChooser.count-1; onTriggered:backend.tools.page("",1) }
            GlassMenuItem { text: "新建今日记录页面"; onTriggered: { createPage.kind="notes"; pageName.text=""; createPage.open() } }
            GlassMenuItem { text: "新建待办页面"; onTriggered: { createPage.kind="tasks"; pageName.text=""; createPage.open() } }
        }
    }
    GlassDialog {
        id: createPage
        parent:Overlay.overlay; anchors.centerIn:parent
        property string kind: "notes"
        title: kind==="rename" ? "重命名" : kind==="notes" ? "新建记录页面" : "新建待办页面"
        standardButtons: Dialog.Ok | Dialog.Cancel
        modal: false
        GlassField { id: pageName; placeholderText: "页面名称"; width: 210 }
        onAccepted: if (kind==="rename") backend.tools.page(pageName.text,0); else if (backend.newPage(kind,pageName.text)) bar.changedPage()
    }
}
