import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "DockCatalog.js" as Catalog

ColumnLayout {
    id:picker
    objectName:"dockChoicePanel"
    required property string selected
    property bool opened:false
    property int groupIndex:0
    readonly property int total:Catalog.total()
    readonly property int optionCount:opened?Catalog.groups[groupIndex].items.length:0
    signal choose(string key)
    spacing:8
    onVisibleChanged:if(!visible)opened=false

    RowLayout {
        Layout.fillWidth:true
        spacing:8
        Label {
            Layout.fillWidth:true
            text:"当前 · "+Catalog.labelOf(picker.selected)
            color:Theme.ink;font.bold:true;elide:Text.ElideRight
        }
        Label {
            text:Catalog.groups[Catalog.groupOf(picker.selected)].label
            color:Theme.secondary;font.pixelSize:11
        }
        GlassButton {
            id:toggle
            objectName:"dockChoiceToggle"
            text:picker.opened?"收起":"更换形象 ("+picker.total+")"
            actionEffects:false
            onClicked:{
                if(!picker.opened)picker.groupIndex=Catalog.groupOf(picker.selected)
                picker.opened=!picker.opened
            }
        }
    }
    Loader {
        id:content
        Layout.fillWidth:true
        active:picker.opened&&picker.visible
        visible:active
        sourceComponent:Component {
            ColumnLayout {
                id:library
                spacing:8
                RowLayout {
                    Layout.fillWidth:true
                    spacing:6
                    Repeater {
                        model:Catalog.groups
                        delegate:GlassButton {
                            required property var modelData
                            required property int index
                            objectName:"dockCategory_"+index
                            Layout.fillWidth:true;Layout.minimumWidth:0
                            text:modelData.label+" · "+modelData.items.length
                            accent:picker.groupIndex===index
                            actionEffects:false
                            onClicked:picker.groupIndex=index
                        }
                    }
                }
                Rectangle {
                    Layout.fillWidth:true
                    implicitHeight:choices.implicitHeight+16
                    radius:12;color:Theme.paper;border.color:Theme.stroke
                    GridLayout {
                        id:choices
                        anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top;anchors.margins:8
                        columns:width>=450?4:width>=260?3:2
                        rowSpacing:6;columnSpacing:6
                        Repeater {
                            id:options
                            model:Catalog.groups[picker.groupIndex].items
                            delegate:AbstractButton {
                                id:option
                                required property var modelData
                                required property int index
                                objectName:"dockChoice_"+modelData.key
                                text:modelData.label
                                readonly property bool chosen:picker.selected===modelData.key
                                Accessible.name:text
                                Accessible.role:Accessible.RadioButton
                                Accessible.checked:chosen
                                Layout.fillWidth:true
                                Layout.minimumWidth:0;Layout.preferredWidth:80
                                Layout.preferredHeight:68
                                padding:0;hoverEnabled:true;focusPolicy:Qt.StrongFocus
                                onClicked:if(!chosen)picker.choose(modelData.key)
                                Keys.onPressed:event=>{
                                    if(event.key===Qt.Key_Return||event.key===Qt.Key_Enter){option.clicked();event.accepted=true;return}
                                    let step=event.key===Qt.Key_Left?-1:event.key===Qt.Key_Right?1:
                                        event.key===Qt.Key_Up?-choices.columns:event.key===Qt.Key_Down?choices.columns:0
                                    if(!step)return
                                    let item=options.itemAt(Math.max(0,Math.min(options.count-1,index+step)))
                                    if(item)item.forceActiveFocus(Qt.TabFocusReason)
                                    event.accepted=true
                                }
                                background:Rectangle {
                                    radius:11;antialiasing:true
                                    color:option.chosen?(Theme.dark?"#453b30":"#deedff"):option.hovered?Theme.sheet:Theme.mist
                                    border.width:option.chosen||option.visualFocus?2:1
                                    border.color:option.chosen||option.visualFocus?(Theme.dark?Theme.gold:Theme.cobalt):Theme.stroke
                                }
                                contentItem:Column {
                                    topPadding:4
                                    Item {
                                        width:parent.width;height:38
                                        Loader {
                                            anchors.centerIn:parent
                                            active:option.visible&&option.modelData.key!=="text"
                                            sourceComponent:Component{
                                                DockFace{kind:option.modelData.key;happy:option.hovered;motion:Theme.motion;idle:false}
                                            }
                                        }
                                        Rectangle {
                                            visible:option.modelData.key==="text"
                                            anchors.centerIn:parent;width:54;height:29;radius:15
                                            color:Theme.sheet;border.color:Theme.stroke
                                            Label{anchors.centerIn:parent;text:"记录";font.bold:true;font.pixelSize:12;color:Theme.ink}
                                        }
                                    }
                                    Label {
                                        width:parent.width;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight
                                        text:option.text;font.pixelSize:12;font.bold:option.chosen
                                        color:option.chosen?(Theme.dark?Theme.gold:Theme.cobalt):Theme.secondary
                                    }
                                }
                            }
                        }
                    }
                }
                Label {
                    Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:11
                    text:"点选即生效；桌面始终只有一个贴边浮标。可以用方向键选择，回车或空格确认。"
                }
            }
        }
    }
}
