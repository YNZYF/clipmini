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
    readonly property bool taskCard:row.kind==="task"
    readonly property bool imageCard:row.kind==="image"
    readonly property color tint:taskCard?(Theme.dark?"#83d8c0":"#287f70"):imageCard?(Theme.dark?"#c6b8f7":"#7861ab"):(Theme.dark?"#9fc8ff":"#386da8")
    transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|(alwaysTop?Qt.WindowStaysOnTopHint:0)
    color:"transparent";title:"轻延 · 桌面贴签"
    minimumWidth:180;minimumHeight:110
    WindowCorners{host:card;radius:18}
    function initialize(){
        let a=backend.desktopPins.fit(row.x||0,row.y||0,row.w||300,row.h||160)
        x=a.x;y=a.y;width=a.w;height=a.h
        alwaysTop=row.top!==false
        ready=true
    }
    function save(){
        if(ready)backend.desktopPins.geometry(row.id,x,y,width,height,alwaysTop)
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
    onClosing:e=>{card.save();if(!backend.desktopPins.quitting){e.accepted=false;backend.desktopPins.remove(card.row.id)}}
    Shortcut{sequence:"Escape";onActivated:card.close()}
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
                        PinGlyph{anchors.centerIn:parent;shape:card.row.kind;ink:card.tint}
                    }
                    Label{
                        anchors.left:parent.left;anchors.leftMargin:35;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter
                        text:card.taskCard?"待办贴签":card.imageCard?"图片贴签":"文字贴签"
                        color:card.tint;font.pixelSize:12;font.weight:Font.DemiBold;elide:Text.ElideRight
                    }
                    MouseArea{anchors.fill:parent;cursorShape:Qt.SizeAllCursor;onPressed:card.startSystemMove()}
                }
                PinAction{objectName:"pinTop";glyph:"pin";text:card.alwaysTop?"取消置顶":"置顶";selected:card.alwaysTop;accent:card.tint
                    onClicked:{card.alwaysTop=!card.alwaysTop;card.show();card.save()}}
                PinAction{id:copy;objectName:"pinCopy";glyph:"copy";text:card.imageCard?"复制原图":"复制内容"
                    onClicked:if(backend.desktopPins.copy(card.row.id))confirm()}
                PinAction{objectName:"pinClose";glyph:"close";text:"移除贴签";danger:true;onClicked:card.close()}
            }
            Rectangle{
                Layout.fillWidth:true;Layout.fillHeight:true;radius:12
                color:Theme.dark?"#a9122332":"#c9ffffff"
                border.color:Theme.dark?"#264e68":"#e2edf7";antialiasing:true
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
                    visible:!card.imageCard;anchors.fill:parent;anchors.margins:6;spacing:1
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
                    ScrollView{
                        Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                        TextArea{
                            text:card.row.text||"";textFormat:TextEdit.PlainText
                            readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap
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
    Connections{
        target:backend.tools
        function onTopologyChanged(){
            let a=backend.desktopPins.fit(card.x,card.y,card.width,card.height)
            card.x=a.x;card.y=a.y;card.width=a.w;card.height=a.h
        }
    }
}
