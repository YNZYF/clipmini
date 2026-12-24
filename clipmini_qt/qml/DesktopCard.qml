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
    minimumWidth:zone?320:note?256:180;minimumHeight:folded?56:110
    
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
    readonly property bool night:Theme.dark
    function refreshGlass(){if(zone && visible)backend.desktopPins.frost(card,night)}
    onVisibleChanged:if(visible)Qt.callLater(refreshGlass)
    onNightChanged:Qt.callLater(refreshGlass)
    function requestDelete(){
        if(folded){folded=false;height=fullHeight}
        erase.open()
    }
    onClosing:e=>{
        if(!backend.desktopPins.quitting){
            e.accepted=false
            if(card.flushNote()){card.save();if(backend.desktopPins.visibility(card.row.id,false))card.hide()}
        }
    }
    Shortcut{sequence:"Escape";enabled:!card.note && !card.zone;onActivated:card.close()}
    Rectangle{
        id:parentGlass;anchors.fill:parent;radius:18;antialiasing:true
        border.color:card.zone?"#62ffffff":Theme.dark?"#507b93":"#ffdce8f6"
        readonly property real alpha:card.row.shade===0 ? 0.39 : card.row.shade===2 ? 0.88 : 0.64
        readonly property color glass:Theme.dark?Qt.rgba(.085,.12,.17,alpha):Qt.rgba(.95,.97,.99,alpha)
        gradient:Gradient{
            GradientStop{position:0;color:card.zone?parentGlass.glass:Theme.dark?(card.taskCard?"#253e40":card.imageCard?"#32364c":"#29435a"):(card.taskCard?"#edf8f4":card.imageCard?"#f2effc":"#eef6ff")}
            GradientStop{position:0.55;color:card.zone?parentGlass.glass:Theme.dark?"#203344":"#fbfdff"}
            GradientStop{position:1;color:card.zone?parentGlass.glass:Theme.dark?"#192b3a":"#e8eff7"}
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
                        textFormat:Text.PlainText;text:card.zone?card.row.text+"  ·  "+(card.row.links||[]).length:card.taskCard?"待办贴签":card.imageCard?"图片贴签":"文字贴签"
                        color:card.zone?Theme.ink:card.tint;font.pixelSize:card.zone?14:12;font.weight:Font.DemiBold;elide:Text.ElideRight
                    }
                    MouseArea{anchors.fill:parent;cursorShape:Qt.SizeAllCursor;onPressed:card.startSystemMove()}
                }
                GlassButton{visible:card.zone;quiet:true;text:card.folded?"展开":"收起";onClicked:{
                    if(card.folded){card.folded=false;card.height=card.fullHeight}
                    else{card.fullHeight=card.height;card.folded=true;card.height=56}
                }}
                GlassButton{visible:card.note;quiet:true;text:"•••";Accessible.name:"文字操作";onClicked:actions.open()
                    GlassMenu{id:actions
                        GlassMenuItem{text:"收藏到记忆窗格";onTriggered:if(card.flushNote())feedback.text=backend.desktopPins.favoriteText(card.row.id)?"已收藏":"未能收藏"}
                        GlassMenuItem{text:"转为待办";onTriggered:if(card.flushNote())backend.tools.transfer("tasks",editor.text)}
                        GlassMenuItem{text:"加入今日记录";onTriggered:if(card.flushNote())backend.tools.transfer("notes",editor.text)}
                    }
                }
                GlassButton{visible:card.zone;quiet:true;text:"•••";Accessible.name:"分区设置";onClicked:{
                    if(card.folded){card.folded=false;card.height=card.fullHeight}
                    zoneMenu.open()
                }
                    GlassMenu{id:zoneMenu
                        GlassMenuItem{text:"修改分区名称";onTriggered:{zoneName.text=card.row.text;rename.open()}}
                        Repeater{
                            model:["轻透","柔雾","浓雾"]
                            GlassMenuItem{required property int index;required property string modelData
                                text:((card.row.shade===undefined?1:card.row.shade)===index?"✓  ":"")+modelData
                                onTriggered:backend.desktopPins.zoneStyle(card.row.id,index)}
                        }
                    }
                }
                PinAction{objectName:"pinTop";glyph:"pin";text:card.alwaysTop?"取消置顶":"置顶";selected:card.alwaysTop;accent:card.tint
                    onClicked:{card.alwaysTop=!card.alwaysTop;card.show();card.save()}}
                PinAction{id:copy;visible:!card.zone;objectName:"pinCopy";glyph:"copy";text:card.imageCard?"复制原图":"复制内容"
                    onClicked:if(card.flushNote() && backend.desktopPins.copy(card.row.id))confirm()}
                PinAction{objectName:"pinDelete";glyph:"trash";text:card.zone?"删除分区":"删除贴签";danger:true;onClicked:card.requestDelete()}
                PinAction{objectName:"pinClose";glyph:"close";text:"关闭并保留";onClicked:card.close()}
            }
            Rectangle{
                visible:!card.folded;Layout.fillWidth:true;Layout.fillHeight:true;radius:12
                color:card.zone?"transparent":Theme.dark?"#a9122332":"#c9ffffff"
                border.color:card.zone?"transparent":Theme.dark?"#264e68":"#e2edf7";antialiasing:true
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
    Dialog{
        id:erase;objectName:"confirmDelete";anchors.centerIn:parent;modal:true;width:Math.min(300,card.width-12);padding:12
        background:SheetSurface{}
        contentItem:ColumnLayout{
            spacing:7
            Label{Layout.fillWidth:true;font.pixelSize:14;font.bold:true;color:Theme.ink;text:card.zone?"删除分区？原文件会保留":"确定删除这张贴签？"}
            RowLayout{
                Layout.fillWidth:true
                Item{Layout.fillWidth:true}
                GlassButton{quiet:true;text:"取消";onClicked:erase.reject()}
                GlassButton{destructive:true;text:"删除";onClicked:erase.accept()}
            }
        }
        onAccepted:backend.desktopPins.remove(card.row.id)
    }
    Dialog{
        id:rename;anchors.centerIn:parent;modal:true;width:Math.min(300,card.width-12);padding:12
        background:SheetSurface{}
        contentItem:RowLayout{
            GlassField{id:zoneName;maximumLength:36;Layout.fillWidth:true;onAccepted:if(text.trim())rename.accept()}
            GlassButton{text:"保存";accent:true;enabled:!!zoneName.text.trim();onClicked:rename.accept()}
        }
        onAccepted:backend.desktopPins.renameZone(card.row.id,zoneName.text)
    }
    Connections{target:Qt.application;ignoreUnknownSignals:true;function onAboutToQuit(){card.flushNote();card.save()}}
    Connections{
        target:backend.tools
        function onTopologyChanged(){
            let a=backend.desktopPins.fit(card.x,card.y,card.width,card.height)
            card.x=a.x;card.y=a.y;card.width=a.w;card.height=a.h
        }
    }
}
