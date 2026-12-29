import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: panel
    objectName:"clipPanel"
    WindowCorners{host:panel;radius:26}
    title:"轻延 · 剪贴板"
    transientParent:null
    flags:Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    color:"transparent"
    property var prefs:backend.tools.prefs
    property bool pinned:prefs.clip_pinned
    property bool joining:false
    property var chosen:[]
    property string newest:""
    Timer{id:clearNew;interval:Theme.slide+Theme.duration;onTriggered:panel.newest=""}
    Connections{target:backend;function onClipArrived(value){
        if(panel.visible && Theme.motion){panel.newest=value;clearNew.restart()}
    }}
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
        if(inserting){backend.services.watchClipPanel(null);inserting=false;hide();return}
        if(visible && !leaving){dismiss();return}
        leaving=false
        if(visible){backend.services.watchClipPanel(panel);travel.play(true);return}
        fit()
        travel.play(true,true)
        // Register the native no-activate handle before any visible hit can take focus.
        backend.services.watchClipPanel(panel)
        show()
        list.positionViewAtBeginning()
    }
    property bool leaving:false
    RevealMotion{
        id:travel;enterTime:Theme.bounce;exitTime:Theme.leaveTime
        onArrived:shown=>{if(!shown && panel.leaving)panel.hide()}
    }
    function dismiss(){
        if(!visible || leaving)return
        // Cancel pending paste immediately even while the panel fades out.
        backend.services.watchClipPanel(null)
        leaving=true
        travel.play(false)
    }
    property bool inserting:false
    property string pendingValue:""
    property string pasted:""
    Timer{id:restore;interval:Theme.confirmMs;onTriggered:panel.pasted=""}
    function submit(items,sep){
        if(inserting)return
        inserting=true
        // Keep the original keyboard target, and wait for one dispatch result.
        backend.services.insertClips(items,sep)
        // The panel stays until dispatch succeeds, allowing safe focus recovery.
        // On success a non-pinned panel closes automatically.
    }
    function pick(value){
        feedback=""
        if(inserting)return
        if(!joining){pendingValue=value;submit([value],"");return}
        chosen=chosen.includes(value)?chosen.filter(t=>t!==value):chosen.concat([value])
    }
    onRowsChanged:{
        let active=new Set(rows.map(c=>c.text))
        chosen=chosen.filter(t=>active.has(t))
    }
    onVisibleChanged:{
        if(!visible && inserting){travel.stop();return}
        backend.services.watchClipPanel(visible?panel:null)
        if(!visible){inserting=false;travel.stop();pendingValue="";pasted="";leaving=false;joining=false;chosen=[];feedback=""}
    }
    Connections {
        target:backend.services
        function onClipResult(error){
            panel.inserting=false
            panel.feedback=error
            if(error){
                panel.pendingValue=""
                if(!panel.visible){travel.amount=1;panel.show()}
                return
            }
            panel.pasted=panel.pendingValue;panel.pendingValue="";restore.restart()
            panel.chosen=[];panel.joining=false
            if(!panel.visible){
                backend.services.watchClipPanel(null)
                panel.pasted=""
            }else if(!panel.pinned)panel.dismiss()
        }
    }
    Connections{target:backend.tools;function onTopologyChanged(){if(panel.visible)panel.fit()}}
    Timer{interval:45;repeat:true;running:panel.visible && !panel.leaving && !panel.inserting && !panel.pinned && !list.orderBoard.owner && !list.orderBoard.activeRail && !drag.pressed && !resize.pressed && !backend.desktopPins.dragging
        onTriggered:if(backend.services.dismissClipPanel())panel.dismiss()}
    Lens{
        surface:"clipboard";anchors.fill:parent;radius:26
        scale:Theme.press+(1-Theme.press)*travel.amount
        opacity:travel.amount
    }
    ColumnLayout{
        enabled:!panel.leaving
        opacity:travel.amount
        transform:Translate{y:7*(1-travel.amount)}
        anchors.fill:parent;anchors.margins:12;spacing:6
        RowLayout{
            Layout.fillWidth:true
            Label{
                text:"剪贴板";font.pixelSize:16;font.bold:true;color:Theme.ink;Layout.fillWidth:true;Layout.preferredHeight:32
                verticalAlignment:Text.AlignVCenter
                MouseArea{
                    id:drag;anchors.fill:parent;cursorShape:Qt.SizeAllCursor
                    property point offset
                    onPressed:e=>offset=mapToItem(panel.contentItem,e.x,e.y)
                    onPositionChanged:e=>{
                        if(!pressed)return
                        let p=mapToGlobal(e.x,e.y)
                        backend.tools.movePanel(panel,Math.round(p.x-offset.x),Math.round(p.y-offset.y))
                    }
                    onReleased:panel.area=backend.tools.clipArea()
                }
            }
            ActionShelf{objectName:"clipTools";label:"剪贴板工具";columns:3;cell:94
            GlassButton{quiet:true;objectName:"clipStandard";text:"普通粘贴";accent:panel.prefs.clip_paste_mode==="standard"
                enabled:!panel.inserting
                ToolTip.visible:hovered;ToolTip.text:"Ctrl+V · 推荐飞书、在线表格及普通应用"
                onClicked:{backend.tools.configure({clip_paste_mode:"standard"});panel.feedback=""}
            }
            GlassButton{quiet:true;objectName:"clipValues";text:"仅粘贴值";accent:panel.prefs.clip_paste_mode==="values"
                enabled:!panel.inserting
                ToolTip.visible:hovered;ToolTip.text:"Ctrl+Shift+V · 仅当目标应用支持此快捷键时使用"
                onClicked:{backend.tools.configure({clip_paste_mode:"values"});panel.feedback=""}
            }
            GlassButton{quiet:true;objectName:"clipLegacy";text:"旧应用";accent:panel.prefs.clip_paste_mode==="legacy"
                enabled:!panel.inserting
                ToolTip.visible:hovered;ToolTip.text:"Shift+Insert · 旧应用专用，不适用于飞书"
                onClicked:{backend.tools.configure({clip_paste_mode:"legacy"});panel.feedback=""}
            }
            GlassButton{quiet:true;objectName:"clipCombine";enabled:!panel.leaving;Layout.preferredWidth:44;text:panel.joining?"取消":"拼接";accent:panel.joining
                onClicked:{panel.chosen=[];panel.feedback="";panel.joining=!panel.joining}}
            GlassButton{quiet:true;objectName:"clipStay";Layout.preferredWidth:64;text:panel.pinned?"已固定":"固定窗口";accent:panel.pinned
                onClicked:backend.tools.configure({clip_pinned:!panel.pinned})}
            }
            GlassButton{quiet:true;Layout.preferredWidth:30;text:"×";font.pixelSize:18;Accessible.name:"关闭剪贴板";onClicked:panel.dismiss()}
        }
        ListView{
            id:list;property var orderBoard:HoldOrder{host:list}
            objectName:"quickClips";Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            spacing:6;model:panel.rows;boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar{}
            Label{anchors.centerIn:parent;visible:list.count===0;text:backend.paused?"已暂停记录":"复制文字或图片后会出现在这里";color:Theme.secondary}
            delegate:ClipEntry{
                id:row;quick:true
                onRemoving:value=>panel.chosen=panel.chosen.filter(t=>t!==value)
                fresh:panel.newest!=="" && modelData.text===panel.newest

                readonly property bool picture:modelData.category==="图片"
                readonly property int order:panel.chosen.indexOf(modelData.text)
                objectName:"quickClip"+index
                readonly property var link:/^https?:\/\/([^\/?#\s@]+)([\/?#]\S*)?$/i.exec(modelData.text.trim())
                readonly property string pathText:link ? (link[2]||"").replace(/[?#].*$/,"") : ""
                width:list.width-8;height:picture?84:(link || summary.lineCount>1?62:52);radius:10
                color:order>=0?Theme.hoverTint:Theme.card
                border.color:order>=0?Theme.ring:"transparent"
                Behavior on border.color {enabled:Theme.motion;ColorAnimation{duration:Theme.duration}}
                RowLayout{
                    id:contents;opacity:row.opened?0:1;anchors.fill:parent;anchors.leftMargin:8;anchors.rightMargin:4;spacing:4
                    scale:hit.pressed ? Theme.press : 1
                    Behavior on scale {enabled:Theme.motion && !hit.pressed;NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
                    Label{visible:panel.joining && !row.picture;text:row.order<0?"○":row.order+1;color:Theme.accent;font.bold:true;Layout.preferredWidth:22;horizontalAlignment:Text.AlignHCenter}
                    ClipBadge{visible:!row.picture;sourceRow:row.modelData;small:true}
                    Item{
                        Layout.fillWidth:true;Layout.minimumWidth:0;Layout.fillHeight:true
                        Image{anchors.fill:parent;anchors.margins:6;visible:row.picture && !!row.modelData.image
                            source:row.modelData.image;sourceSize.height:160;fillMode:Image.PreserveAspectFit;horizontalAlignment:Image.AlignLeft;asynchronous:true;cache:false}
                        Column{
                            visible:!row.picture || !row.modelData.image
                            width:parent.width;anchors.verticalCenter:parent.verticalCenter;spacing:3
                            Text{
                                id:summary;width:parent.width
                                text:row.picture?"图片已失效":row.link?row.link[1]:row.modelData.text
                                textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:row.link?1:2
                                elide:Text.ElideRight;color:Theme.ink;font.pixelSize:14;lineHeight:1.14
                            }
                            Text{
                                width:parent.width;visible:!!row.link
                                text:row.pathText+(row.link && /[?#]/.test(row.link[2]||"")?" …":"")
                                textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:12
                            }
                        }
                    }
                    Label{
                        id:pastedTick;visible:panel.pasted===row.modelData.text;text:"✓";color:Theme.success;font.bold:true;font.pixelSize:18
                        onVisibleChanged:if(visible)pop.restart()
                        NumberAnimation{id:pop;target:pastedTick;property:"scale";from:Theme.markScale;to:1;duration:Theme.bounce;easing.type:Easing.OutBack;easing.overshoot:Theme.spring}
                    }
                    ActionGrip{id:actionHandle;rail:row.sortingRail;objectName:"quickActionGrip"+row.index;Layout.preferredWidth:26}
                    MoveGrip{id:clipHandle;rail:row.sortingRail;objectName:"quickMove"+row.index;Layout.preferredWidth:26}
                    PinDrag{id:desktopPin;visible:panel.width>=435;pinKind:"clip";key:row.modelData.text;Layout.preferredWidth:30;objectName:"quickDesktopPin"+row.index}
                    KeepButton{id:keep;quiet:true;implicitHeight:30;Layout.preferredWidth:30;font.pixelSize:17;value:row.modelData.text;compact:true
                        onResult:ok=>panel.feedback=ok?"已收藏到记忆窗格":"收藏失败，请检查原图或磁盘空间"}
                    
                }
                MouseArea{
                    id:hit;anchors.fill:parent;anchors.rightMargin:row.width-contents.x-actionHandle.x+2
                    enabled:!row.picture || (!panel.joining && !!row.modelData.image)
                    hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                    onClicked:if(!row.sorting&&!row.opened)panel.pick(row.modelData.text)
                }
                opacity:panel.joining && picture ? .48 : 1
            }
        }
        JoinStrip{values:panel.chosen;onReordered:ordered=>panel.chosen=ordered}
        RowLayout{
            visible:panel.joining
            Repeater{
                model:["换行","空格","逗号","无"]
                GlassButton{quiet:true;required property int index;required property string modelData
                    text:modelData;accent:index===panel.separator;padding:6;Layout.fillWidth:true
                    onClicked:panel.separator=index}
            }
            GlassButton{padding:6;font.pixelSize:12;objectName:"clipInsert";implicitHeight:30;text:"粘贴 "+panel.chosen.length;accent:true;enabled:panel.chosen.length>0
                onClicked:{panel.submit(panel.chosen,["\n"," ","，",""][panel.separator])}}
        }
        Label{Layout.fillWidth:true;Layout.rightMargin:20;elide:Text.ElideRight;font.pixelSize:12;color:panel.feedback?Theme.warning:Theme.secondary
            text:panel.feedback||(panel.joining?"选择多条后拖动排序":panel.prefs.clip_paste_mode==="values"?"仅粘贴值 · Ctrl+Shift+V":panel.prefs.clip_paste_mode==="legacy"?"旧应用 · Shift+Insert":panel.pinned?"已固定 · 点击可连续粘贴":"点击直接粘贴 · Ctrl+V")}
    }
    MouseArea{
        id:resize;enabled:!panel.leaving;opacity:travel.amount;objectName:"clipResize";width:30;height:30;anchors.bottom:parent.bottom;anchors.right:parent.right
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
