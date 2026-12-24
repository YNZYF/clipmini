import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id:card
    objectName:"desktopCard"
    required property var row
    property bool alwaysTop:true
    property bool ready:false
    readonly property bool zone:row.kind==="zone"
    readonly property bool note:row.kind==="text"
    property bool folded:false
    property int fullHeight:300
    function flushNote(){
        if(!note || !ready || editor.text===row.text)return true
        if(!backend.desktopPins.editText(row.id,editor.text)){feedback.text="保存失败，请检查内容";return false}
        feedback.text=""
        return true
    }
    Timer{id:writeDelay;interval:600;onTriggered:card.flushNote()}
    
    readonly property bool taskCard:row.kind==="task"
    readonly property bool imageCard:row.kind==="image"
    readonly property color tint:taskCard?(Theme.dark?"#83d8c0":"#287f70"):imageCard?(Theme.dark?"#c6b8f7":"#7861ab"):(Theme.dark?"#9fc8ff":"#386da8")
    transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|(alwaysTop?Qt.WindowStaysOnTopHint:0)
    color:"transparent";title:"轻延 · 桌面贴签"
    minimumWidth:zone?290:note?230:180;minimumHeight:folded?50:110
    
    function initialize(){
        let a=backend.desktopPins.fit(row.x||0,row.y||0,row.w||300,row.h||160)
        x=a.x;y=a.y;width=a.w;height=a.h
        alwaysTop=row.top!==false
        ready=true
    }
    function save(){
        if(ready)backend.desktopPins.geometry(row.id,x,y,width,folded?fullHeight:height,alwaysTop)
    }
    function zoom(factor){
        let a=backend.desktopPins.fit(x,y,Math.round(width*factor),Math.round(height*factor))
        x=a.x;y=a.y;width=a.w;height=a.h
        save()
    }
    Timer{id:persist;interval:280;onTriggered:card.save()}
    onXChanged:if(ready)persist.restart()
    onYChanged:if(ready)persist.restart()
    onWidthChanged:if(ready)persist.restart()
    onHeightChanged:if(ready)persist.restart()
    onClosing:e=>{card.save();if(!backend.desktopPins.quitting){e.accepted=false;if(card.note || card.zone)erase.open();else backend.desktopPins.remove(card.row.id)}}
    Shortcut{sequence:"Escape";enabled:!card.note && !card.zone;onActivated:card.close()}
    Rectangle{
        anchors.fill:parent;radius:18;antialiasing:true
        border.color:Theme.dark?"#507b93":"#ffdce8f6"
        gradient:Gradient{
            GradientStop{position:0;color:Theme.dark?(card.taskCard?"#253e40":card.imageCard?"#32364c":"#29435a"):(card.taskCard?"#edf8f4":card.imageCard?"#f2effc":"#eef6ff")}
            GradientStop{position:0.55;color:Theme.dark?"#203344":"#fbfdff"}
            GradientStop{position:1;color:Theme.dark?"#192b3a":"#e8eff7"}
        }
        ColumnLayout{
            anchors.fill:parent;anchors.margins:10;spacing:5
            RowLayout{
                Layout.fillWidth:true;spacing:2
                Item{
                    Layout.fillWidth:true;implicitHeight:30
                    Rectangle{
                        width:28;height:28;radius:9;anchors.verticalCenter:parent.verticalCenter
                        color:Qt.tint(Theme.field,Qt.rgba(card.tint.r,card.tint.g,card.tint.b,0.13))
                        PinGlyph{anchors.centerIn:parent;shape:card.zone?"text":card.row.kind;ink:card.tint}
                    }
                    Label{
                        anchors.left:parent.left;anchors.leftMargin:35;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter
                        text:card.zone?card.row.text:card.taskCard?"待办贴签":card.imageCard?"图片贴签":"文字贴签"
                        color:card.tint;font.pixelSize:12;font.weight:Font.DemiBold;elide:Text.ElideRight
                    }
                    MouseArea{anchors.fill:parent;cursorShape:Qt.SizeAllCursor;onPressed:card.startSystemMove()}
                }
                GlassButton{visible:card.zone;quiet:true;text:card.folded?"展开":"收起";onClicked:{
                    if(card.folded){card.folded=false;card.height=card.fullHeight}
                    else{card.fullHeight=card.height;card.folded=true;card.height=50}
                }}
                GlassButton{visible:card.note || card.zone;quiet:true;text:"•••";Accessible.name:"更多操作";onClicked:actions.open()
                    Menu{id:actions
                        MenuItem{text:"收藏到记忆窗格";enabled:card.note;onTriggered:if(card.flushNote())feedback.text=backend.desktopPins.favoriteText(card.row.id)?"已收藏":"未能收藏"}
                        MenuItem{text:"转为待办";enabled:card.note;onTriggered:if(card.flushNote())backend.tools.transfer("tasks",editor.text)}
                        MenuItem{text:"加入今日记录";enabled:card.note;onTriggered:if(card.flushNote())backend.tools.transfer("notes",editor.text)}
                        MenuItem{text:"分区改名";enabled:card.zone;onTriggered:{zoneName.text=card.row.text;rename.open()}}
                        MenuItem{text:"删除";onTriggered:erase.open()}
                    }
                }
                PinAction{objectName:"pinTop";glyph:"pin";text:card.alwaysTop?"取消置顶":"置顶";selected:card.alwaysTop;accent:card.tint
                    onClicked:{card.alwaysTop=!card.alwaysTop;card.show();card.save()}}
                PinAction{id:copy;visible:!card.zone;objectName:"pinCopy";glyph:"copy";text:card.imageCard?"复制原图":"复制内容"
                    onClicked:if(card.flushNote() && backend.desktopPins.copy(card.row.id))confirm()}
                PinAction{objectName:"pinClose";glyph:"close";text:"移除贴签";danger:true;onClicked:card.close()}
            }
            Rectangle{
                visible:!card.folded;Layout.fillWidth:true;Layout.fillHeight:true;radius:12
                color:Theme.dark?"#a9122332":"#c9ffffff"
                border.color:Theme.dark?"#264e68":"#e2edf7";antialiasing:true
                Loader{anchors.fill:parent;anchors.margins:6;active:card.zone;sourceComponent:Component{ZoneBody{dataRow:card.row}}}
                Image{
                    visible:card.imageCard;anchors.fill:parent;anchors.margins:5
                    source:card.row.image||"";fillMode:Image.PreserveAspectFit;cache:false;asynchronous:true
                    sourceSize.width:1800;sourceSize.height:1800;mipmap:true;smooth:true
                    MouseArea{
                        anchors.fill:parent;cursorShape:Qt.OpenHandCursor
                        onPressed:card.startSystemMove()
                        onWheel:e=>card.zoom(e.angleDelta.y>0?1.12:1/1.12)
                    }
                }
                ColumnLayout{
                    visible:!card.imageCard && !card.zone;anchors.fill:parent;anchors.margins:6;spacing:1
                    RowLayout{
                        visible:card.taskCard;Layout.fillWidth:true;spacing:3
                        GlassCheck{
                            checked:!!card.row.completed;enabled:!card.row.missing
                            objectName:"pinnedTaskCheck"
                            onClicked:backend.toggleTask(card.row.task)
                        }
                        Label{
                            Layout.fillWidth:true;text:card.row.missing?"原待办已删除":card.row.completed?"已完成":"待完成"
                            color:card.row.completed?Theme.success:Theme.secondary;font.pixelSize:11;elide:Text.ElideRight
                        }
                        Label{
                            visible:!!card.row.due;Layout.maximumWidth:115
                            text:(card.row.due||"")+(card.row.clock?" "+card.row.clock:"")
                            color:card.tint;font.pixelSize:11;elide:Text.ElideRight
                        }
                    }
                    Label{id:feedback;visible:card.note && !!text;color:Theme.secondary;font.pixelSize:11}
                    ScrollView{
                        Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                        TextArea{
                            id:editor;objectName:"pinEditor"
                            text:card.row.text||"";onTextChanged:if(card.ready && card.note && text!==card.row.text)writeDelay.restart()
                            onActiveFocusChanged:if(!activeFocus && card.ready && card.note)card.flushNote()
                            textFormat:TextEdit.PlainText
                            readOnly:!card.note;selectByMouse:true;wrapMode:TextEdit.Wrap
                            font.pixelSize:card.taskCard?14:15;font.strikeout:!!card.row.completed
                            color:card.row.completed?Theme.secondary:Theme.ink;background:null;padding:5
                        }
                    }
                }
            }
        }
        Item{
            anchors.right:parent.right;anchors.bottom:parent.bottom;width:18;height:18
            PinGlyph{shape:"resize";ink:card.tint;anchors.centerIn:parent;scale:.62;opacity:.72}
            MouseArea{anchors.fill:parent;cursorShape:Qt.SizeFDiagCursor;onPressed:card.startSystemResize(Qt.RightEdge|Qt.BottomEdge)}
        }
    }
    Dialog{id:erase;objectName:"confirmDelete";anchors.centerIn:parent;modal:true;standardButtons:Dialog.Yes|Dialog.No
        Label{text:card.zone?"移除分区？原文件会保留":"删除这张文字贴签？"}
        onAccepted:backend.desktopPins.remove(card.row.id)}
    Dialog{id:rename;anchors.centerIn:parent;modal:true;standardButtons:Dialog.Ok|Dialog.Cancel
        TextField{id:zoneName;maximumLength:36;width:180}
        onAccepted:backend.desktopPins.renameZone(card.row.id,zoneName.text)}
    Connections{target:Qt.application;ignoreUnknownSignals:true;function onAboutToQuit(){card.flushNote();card.save()}}
    Connections{
        target:backend.tools
        function onTopologyChanged(){
            let a=backend.desktopPins.fit(card.x,card.y,card.width,card.height)
            card.x=a.x;card.y=a.y;card.width=a.w;card.height=a.h
        }
    }
}
