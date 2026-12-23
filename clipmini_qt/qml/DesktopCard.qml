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
    transientParent:null
    flags:Qt.Tool|Qt.FramelessWindowHint|(alwaysTop?Qt.WindowStaysOnTopHint:0)
    color:"transparent";title:"轻延 · 桌面贴签"
    minimumWidth:180;minimumHeight:110
    WindowCorners{host:card;radius:15}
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
    Rectangle {
        anchors.fill:parent;radius:15;antialiasing:true
        color:Theme.sheet;border.color:Theme.stroke
        ColumnLayout {
            anchors.fill:parent;anchors.margins:9;spacing:5
            RowLayout{
                Layout.fillWidth:true;spacing:4
                Rectangle{
                    Layout.fillWidth:true;implicitHeight:30;color:"transparent"
                    Label{
                        anchors.verticalCenter:parent.verticalCenter
                        text:card.row.kind==="task"?"待办":card.row.kind==="image"?"贴图":"剪贴板"
                        color:Theme.secondary;font.pixelSize:12;font.bold:true
                    }
                    MouseArea{anchors.fill:parent;cursorShape:Qt.SizeAllCursor;onPressed:card.startSystemMove()}
                }
                GlassButton{quiet:true;text:card.alwaysTop?"置顶":"普通";Accessible.name:"切换窗口置顶";accent:card.alwaysTop
                    onClicked:{card.alwaysTop=!card.alwaysTop;card.show();card.save()}}
                GlassButton{quiet:true;text:"复制";onClicked:backend.desktopPins.copy(card.row.id)}
                GlassButton{quiet:true;text:"×";Accessible.name:"关闭贴签";onClicked:card.close()}
            }
            Image {
                visible:card.row.kind==="image";Layout.fillWidth:true;Layout.fillHeight:true
                source:card.row.image||"";fillMode:Image.PreserveAspectFit;cache:false
                MouseArea{
                    anchors.fill:parent;cursorShape:Qt.OpenHandCursor
                    onPressed:card.startSystemMove()
                    onWheel:e=>card.zoom(e.angleDelta.y>0?1.12:1/1.12)
                }
            }
            RowLayout{
                visible:card.row.kind==="task";Layout.fillWidth:true
                GlassCheck{
                    checked:!!card.row.completed;enabled:!card.row.missing
                    objectName:"pinnedTaskCheck"
                    onClicked:backend.toggleTask(card.row.task)
                }
                Label{Layout.fillWidth:true;text:card.row.missing?"原待办已删除 · 内容副本":card.row.completed?"已完成":"待完成";color:Theme.secondary;font.pixelSize:12}
                Label{text:(card.row.due||"")+" "+(card.row.clock||"");color:Theme.secondary;font.pixelSize:11;visible:!!card.row.due}
            }
            ScrollView{
                visible:card.row.kind!=="image"
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                TextArea{
                    text:card.row.text||"";textFormat:TextEdit.PlainText
                    readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap
                    font.pixelSize:15;font.strikeout:!!card.row.completed
                    color:Theme.ink;background:null;padding:4
                }
            }
        }
        MouseArea{
            anchors.right:parent.right;anchors.bottom:parent.bottom
            width:13;height:13;cursorShape:Qt.SizeFDiagCursor
            onPressed:card.startSystemResize(Qt.RightEdge|Qt.BottomEdge)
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
