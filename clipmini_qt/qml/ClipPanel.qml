import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: panel
    objectName:"clipPanel"
    title:"轻记 · 剪贴板"
    transientParent:null
    flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    color:"transparent"
    property var prefs:backend.tools.prefs
    property bool pinned:prefs.clip_pinned
    property bool joining:false
    property var chosen:[]
    property int separator:0
    property string feedback:""
    property var rows:visible?backend.clips:[]
    property var area:backend.tools.clipArea()
    function fit(){
        area=backend.tools.clipArea()
        width=Math.min(area.w,Math.max(330,prefs.clip_width))
        height=Math.min(area.h,Math.max(264,prefs.clip_height))
        x=Math.max(area.x,Math.min(area.cx+12,area.x+area.w-width))
        y=Math.max(area.y,Math.min(area.cy+14,area.y+area.h-height))
    }
    function toggle(){
        if(visible){hide();return}
        fit()
        show()
        list.positionViewAtBeginning()
    }
    function pick(value){
        feedback=""
        if(!joining){backend.services.insertClips([value],"");return}
        chosen=chosen.includes(value)?chosen.filter(t=>t!==value):chosen.concat([value])
    }
    onRowsChanged:{
        let active=new Set(rows.map(c=>c.text))
        chosen=chosen.filter(t=>active.has(t))
    }
    onVisibleChanged:{
        backend.services.watchClipPanel(visible?panel:null)
        if(!visible){joining=false;chosen=[];feedback=""}
    }
    Connections {
        target:backend.services
        function onClipResult(error){
            panel.feedback=error
            if(error)return
            panel.chosen=[];panel.joining=false
            if(!panel.pinned)panel.hide()
        }
    }
    Connections{target:backend.tools;function onTopologyChanged(){if(panel.visible)panel.fit()}}
    Timer{interval:45;repeat:true;running:panel.visible && !panel.pinned && !drag.pressed && !resize.pressed
        onTriggered:if(backend.services.dismissClipPanel())panel.hide()}
    Lens{surface:"clipboard";anchors.fill:parent;radius:22}
    ColumnLayout{
        anchors.fill:parent;anchors.margins:12;spacing:8
        RowLayout{
            Layout.fillWidth:true
            Label{
                text:"剪贴板";font.pixelSize:17;font.bold:true;color:Theme.ink;Layout.fillWidth:true;Layout.preferredHeight:36
                verticalAlignment:Text.AlignVCenter
                MouseArea{
                    id:drag;anchors.fill:parent;cursorShape:Qt.SizeAllCursor
                    property point offset
                    onPressed:e=>offset=mapToItem(panel.contentItem,e.x,e.y)
                    onPositionChanged:e=>{
                        if(!pressed)return
                        let p=mapToGlobal(e.x,e.y)
                        panel.x=p.x-offset.x;panel.y=p.y-offset.y
                    }
                    onReleased:panel.area=backend.tools.clipArea()
                }
            }
            GlassButton{objectName:"clipCombine";text:panel.joining?"取消":"拼接";accent:panel.joining
                onClicked:{panel.chosen=[];panel.feedback="";panel.joining=!panel.joining}}
            GlassButton{objectName:"clipStay";text:panel.pinned?"已固定":"固定窗口";accent:panel.pinned
                onClicked:backend.tools.configure({clip_pinned:!panel.pinned})}
            GlassButton{text:"×";font.pixelSize:18;Accessible.name:"关闭剪贴板";onClicked:panel.hide()}
        }
        ListView{
            id:list;objectName:"quickClips";Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            spacing:6;model:panel.rows;boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar{}
            Label{anchors.centerIn:parent;visible:list.count===0;text:backend.paused?"已暂停记录":"复制文字或图片后会出现在这里";color:Theme.secondary}
            delegate:Rectangle{
                id:row
                required property var modelData
                required property int index
                readonly property bool picture:modelData.category==="图片"
                readonly property int order:panel.chosen.indexOf(modelData.text)
                objectName:"quickClip"+index
                width:list.width-7;height:picture?92:70;radius:15
                color:"transparent"
                border.color:order>=0?Theme.ring:"transparent"
                EntryRule{}
                RowLayout{
                    anchors.fill:parent;anchors.margins:8
                    Label{visible:panel.joining && !row.picture;text:row.order<0?"○":row.order+1;color:Theme.accent;font.bold:true;Layout.preferredWidth:22;horizontalAlignment:Text.AlignHCenter}
                    Item{
                        Layout.fillWidth:true;Layout.fillHeight:true
                        Image{anchors.fill:parent;visible:row.picture && !!row.modelData.image
                            source:row.modelData.image;sourceSize.height:160;fillMode:Image.PreserveAspectFit;horizontalAlignment:Image.AlignLeft;asynchronous:true;cache:false}
                        Label{anchors.fill:parent;visible:!row.picture || !row.modelData.image
                            text:row.picture?"图片已失效":row.modelData.text;textFormat:Text.PlainText;color:Theme.ink
                            wrapMode:Text.Wrap;maximumLineCount:3;elide:Text.ElideRight;verticalAlignment:Text.AlignVCenter}
                    }
                    KeepButton{id:keep;value:row.modelData.text;compact:true
                        onResult:ok=>panel.feedback=ok?"已收藏到记忆窗格":"收藏失败，请检查原图或磁盘空间"}
                    GlassButton{id:pin;tone:GlassButton.Pin;text:row.modelData.pinned?"取消置顶":"置顶";accent:row.modelData.pinned;implicitHeight:30;padding:7
                        onClicked:backend.pinClip(row.modelData.text)}
                }
                MouseArea{
                    id:hit;anchors.fill:parent;anchors.rightMargin:pin.width+keep.width+18
                    enabled:!row.picture || (!panel.joining && !!row.modelData.image)
                    hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                    onClicked:panel.pick(row.modelData.text)
                }
                opacity:panel.joining && picture ? .48 : 1
            }
        }
        RowLayout{
            visible:panel.joining
            Repeater{
                model:["换行","空格","逗号","无"]
                GlassButton{required property int index;required property string modelData
                    text:modelData;accent:index===panel.separator;padding:6;Layout.fillWidth:true
                    onClicked:panel.separator=index}
            }
            GlassButton{objectName:"clipInsert";text:"粘贴 "+panel.chosen.length;accent:true;enabled:panel.chosen.length>0
                onClicked:backend.services.insertClips(panel.chosen,["\n"," ","，",""][panel.separator])}
        }
        Label{Layout.fillWidth:true;Layout.rightMargin:20;elide:Text.ElideRight;font.pixelSize:12;color:panel.feedback?Theme.warning:Theme.secondary
            text:panel.feedback||(panel.joining?"按选择顺序拼接文字":panel.pinned?"已固定 · 点击可连续粘贴":"点击直接粘贴 · 再按快捷键收起")}
    }
    MouseArea{
        id:resize;objectName:"clipResize";width:30;height:30;anchors.bottom:parent.bottom;anchors.right:parent.right
        cursorShape:Qt.SizeFDiagCursor
        Label{anchors.centerIn:parent;text:"◢";color:Theme.secondary}
        property point start
        property size initial
        onPressed:e=>{start=mapToGlobal(e.x,e.y);initial=Qt.size(panel.width,panel.height);panel.area=backend.tools.clipArea()}
        onPositionChanged:e=>{
            if(!pressed)return
            let p=mapToGlobal(e.x,e.y),a=panel.area
            panel.width=Math.min(a.w,Math.max(330,initial.width+p.x-start.x))
            panel.height=Math.min(a.h,Math.max(264,initial.height+p.y-start.y))
            panel.x=Math.max(a.x,Math.min(panel.x,a.x+a.w-panel.width))
            panel.y=Math.max(a.y,Math.min(panel.y,a.y+a.h-panel.height))
        }
        onReleased:backend.tools.configure({clip_width:panel.width,clip_height:panel.height})
    }
}
