import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
ColumnLayout {
    id:root
    readonly property var localColors:Theme.forWindow(Window.window)
    function placement(){
        if(album)return {title:"记忆窗格",scope:albumPane.photos?"pictures":"texts",rows:albumPane.filtered.map(t=>({uid:t.uid,title:t.text,kind:t.date,image:t.image}))}
        return {title:"剪贴板",scope:"clipboard",rows:results.map(t=>({uid:t.text,title:t.text,kind:t.category,image:t.image}))}
    }
    function openPlaced(uid){
        if(album){
            let row=albumPane.filtered.find(t=>t.uid===uid)
            if(row)albumPane.inspect(row)
        }else{
            let row=results.find(t=>t.text===uid)
            if(row){current=row;preview.open()}
        }
    }
    property bool compact:false
    readonly property bool slim:compact||width<530
    readonly property bool interacting:preview.visible||picture.visible||clipAssistant.visible||remove.visible||toTasks.visible||query.activeFocus||!!historyList.orderBoard.owner||!!historyList.orderBoard.activeRail||pauseMenu.visible
    spacing:compact?4:7
    LazySurface{id:rules;owner:root;retentionMs:-1;factory:Component{Rules{}}}
    LazySurface{id:picture;owner:root;factory:Component{Picture{}}}
    property bool album:false
    function post(row){
        let a=backend.tools.clipArea()
        backend.desktopPins.pinClip(row.text||"",row.uid||"",a.cx,a.cy)
    }
    RowLayout{
        visible:!root.compact
        GlassButton{text:"历史记录";accent:!root.album;onClicked:root.album=false}
        GlassButton{objectName:"albumToggle";text:"记忆窗格";accent:root.album;onClicked:{root.chosen=[];root.album=true}}
ActionShelf{label:"剪贴板工具";text:opened?"收起":"管理"
        GlassButton{text:"悬浮板";onClicked:backend.services.clipRequested()}
        GlassButton{text:"规则";onClicked:rules.open()}
        GlassButton{text:"截图";onClicked:backend.services.screenshotRequested()}
        GlassButton{text:"区域提字";visible:!root.album;onClicked:backend.services.regionRequested()}
}
    }
    MemoryPane{id:albumPane;visible:root.album;Layout.fillWidth:true;Layout.fillHeight:true;onPost:row=>root.post(row);onAnnotate:row=>picture.begin(row)}
    property var chosen:[]
    property string newest:""
    Timer{id:clearNew;interval:Theme.slide+Theme.duration;onTriggered:root.newest=""}
    Connections{target:backend;function onClipArrived(value){
        if(root.visible && Theme.motion){root.newest=value;clearNew.restart()}
    }}
    property var library:visible && Window.window && Window.window.visible?backend.clips:[]
    readonly property int pinCount:library.filter(c=>c.pinned).length
    readonly property bool foldPins:backend.tools.prefs.fold_pins
    property var groups:Array.from(new Set(library.filter(c=>c.pinned).reduce((groups,c)=>groups.concat(c.tags),[])))
    property var results:{
        let needle=query.text.toLowerCase().trim()
        // Filter the complete local text once in Python and return only
        // compact row positions; don't lowercase every long clip in QML.
        let hits=needle?new Set(backend.searchClipPositions(needle)):null
        return library.filter((c,i)=>{
            if(c.pinned && foldPins && filter.currentIndex===0 && !query.text.trim())return false
            if(filter.currentIndex>=9){
                if(!c.pinned || !c.tags.includes(filter.currentText.slice(5)))return false
            }else if(filter.currentIndex>0 && filter.currentText!==c.category && filter.currentText!==c.detail && !(filter.currentIndex===4 && c.pinned))return false
            return !hits || hits.has(i)
        })
    }
    property var selectable:Array.from(new Set(results.filter(c=>c.category!=="图片").map(c=>c.text)))
    onSelectableChanged:{
        let remaining=new Set(selectable)
        let kept=chosen.filter(t=>remaining.has(t))
        if(kept.length!==chosen.length){chosen=kept;remove.close();toTasks.close()}
    }
    Shortcut{sequence:"Ctrl+F";enabled:root.visible && !root.album && !preview.visible && !clipAssistant.visible && !remove.visible;onActivated:{query.forceActiveFocus();query.selectAll()}}
    property var current:({})
    LazyAssistant{id:clipAssistant;owner:root;fromClips:true}
    onVisibleChanged:if(!visible){clipAssistant.close();picture.close();preview.close();current={}}
    Connections{
        target:root.Window.window
        function onVisibleChanged(){if(!root.Window.window.visible && clipAssistant.visible)clipAssistant.close()}
    }
    RowLayout {
        visible:!root.album
        GlassField {id:query;objectName:"clipFilter";Layout.fillWidth:true;Layout.minimumWidth:40;placeholderText:root.slim?"搜索剪贴板":"搜索内容或标签"}
        GlassChoice {id:filter;objectName:"clipKind";Layout.preferredWidth:root.slim?74:103;model:["全部","文字","图片","链接","置顶","邮箱","电话","路径","色值"].concat(root.groups.map(g=>"置顶 · "+g))}
        GlassButton{
            visible:!root.slim;text:backend.paused?"恢复":"暂停"
            accent:backend.paused
            onClicked:if(backend.paused)backend.pauseCapture();else pauseMenu.open()
            GlassMenu{
                id:pauseMenu
                GlassMenuItem{text:"暂停 5 分钟";onTriggered:backend.pauseFor(5)}
                GlassMenuItem{text:"暂停 15 分钟";onTriggered:backend.pauseFor(15)}
                GlassMenuItem{text:"暂停 1 小时";onTriggered:backend.pauseFor(60)}
                GlassMenuItem{text:"暂停至手动恢复";onTriggered:backend.pauseCapture()}
            }
        }
ActionShelf{label:"选择与撤回";text:opened?"收起":"选择"
        GlassButton{visible:root.slim;text:backend.paused?"恢复":"暂停";onClicked:if(backend.paused)backend.pauseCapture();else backend.pauseFor(15)}
        GlassButton{visible:root.compact;text:"悬浮板";onClicked:backend.services.clipRequested()}
        GlassButton{text:"全选文字";enabled:root.selectable.length>0;onClicked:root.chosen=root.selectable.slice()}
        GlassButton{text:"撤回";onClicked:backend.undoAction("clips")}
}
    }
    RowLayout{
        visible:!root.album && backend.services.queueSize>0
        Label{text:"切换到目标窗口，Ctrl+Alt+N 逐条粘贴 · 余 "+backend.services.queueSize+" 条";Layout.fillWidth:true;wrapMode:Text.Wrap;color:root.localColors.accent}
        GlassButton{text:"停止";onClicked:backend.services.stopQueue()}
    }
    Label{
        visible:!root.album && backend.paused;Layout.fillWidth:true;color:root.localColors.accent
        text:"剪贴板记录已暂停 · "+(backend.resumeTime?backend.resumeTime+" 自动恢复":"等待手动恢复")
    }
    JoinStrip{values:root.chosen;onReordered:ordered=>root.chosen=ordered}
    Flow {
        Layout.fillWidth:true;spacing:5
        visible:root.chosen.length>0
        Label{text:"已选 "+root.chosen.length;height:36;verticalAlignment:Text.AlignVCenter;color:root.localColors.secondary}
        GlassChoice{id:sep;width:96;model:["换行","空格","逗号","无分隔"]}
ActionShelf{label:"处理选中内容"
        GlassButton{text:"AI";enabled:!backend.assistant.busy;onClicked:clipAssistant.begin(root.chosen.join("\n"))}
        GlassButton{text:"拼接复制";accent:true;onClicked:{backend.tools.join(root.chosen,["\n"," ","，",""][sep.currentIndex]);root.chosen=[]}}
        GlassButton{text:"连续粘贴";visible:backend.services.windows && !backend.services.queueSize;onClicked:if(backend.services.startQueue(root.chosen))root.chosen=[]}
        GlassButton{text:"转待办";onClicked:toTasks.open()}
        GlassButton{text:"删除";destructive:true;onClicked:remove.open()}
}
        GlassButton{text:"取消";onClicked:root.chosen=[]}
    }
    RowLayout{
        visible:!root.album && root.pinCount>0 && filter.currentIndex===0 && !query.text.trim()
        Layout.fillWidth:true
        GlassButton{
            objectName:"foldPinned"
            text:(root.foldPins?"›  展开置顶":"⌄  收起置顶")+"  "+root.pinCount
            implicitHeight:30;padding:6
            onClicked:backend.tools.configure({fold_pins:!root.foldPins})
        }
        Rectangle{Layout.fillWidth:true;height:1;color:root.localColors.divider}
        Label{text:"最近复制  "+(root.library.length-root.pinCount);font.pixelSize:12;color:root.localColors.secondary}
    }
    ListView {
        id:historyList;property var orderBoard:HoldOrder{host:historyList}
        objectName:"historyRows"
        Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:6
        visible:!root.album
        boundsBehavior:Flickable.StopAtBounds
        ScrollBar.vertical:ScrollBar{}
        model:root.results
        cacheBuffer:96
        Label{anchors.centerIn:parent;visible:!root.results.length;text:query.text?"没有匹配的内容":root.foldPins && root.pinCount?"置顶内容已收起":"暂无内容";color:root.localColors.secondary}
        delegate:ClipEntry {
            fresh:root.newest!=="" && modelData.text===root.newest
            id:entry
            onInspect:label=>{
                root.current=entry.modelData
                if(label==="AI")clipAssistant.begin(root.current.text)
                else if(label==="提字")clipAssistant.begin("",11,root.current.text)
                else if(label==="标注")picture.begin(root.current)
                else preview.open()
            }
            onRemoving:value=>root.chosen=root.chosen.filter(t=>t!==value)
            readonly property bool selected:root.chosen.includes(modelData.text)
            readonly property var link:modelData.category==="链接"&&modelData.text.length<=4096?/^https?:\/\/([^\/?#\s@]+)([\/?#]\S*)?$/i.exec(modelData.text.trim()):null
            readonly property string pathText:link ? (link[2]||"").replace(/[?#].*$/,"") : ""
            width:ListView.view.width-8
            height:modelData.image?74:link || summary.lineCount>1?(root.slim?61:67):(root.slim?46:53)
            radius:10
            color:selected?root.localColors.hoverTint:root.localColors.card
            RowLayout {
                opacity:1-entry.sortingRail.openFraction
                anchors.fill:parent;anchors.leftMargin:7;anchors.rightMargin:6;spacing:root.slim?4:8
                GlassCheck{
                    visible:!root.compact&&entry.modelData.category!=="图片";checked:entry.selected
                    indicator.implicitWidth:16;indicator.implicitHeight:16
                    Accessible.name:"选择此条记录"
                    onClicked:root.chosen=checked?root.chosen.concat([entry.modelData.text]):root.chosen.filter(t=>t!==entry.modelData.text)
                }
                ClipBadge{visible:!entry.modelData.image;sourceRow:entry.modelData;small:root.slim}
                Image{visible:!!entry.modelData.image;TapHandler{onTapped:picture.begin(entry.modelData)} source:entry.modelData.image;cache:false;sourceSize.width:150;asynchronous:true;Layout.preferredWidth:54;Layout.preferredHeight:54;fillMode:Image.PreserveAspectFit}
                Item{
                    Layout.fillWidth:true;Layout.minimumWidth:0;Layout.fillHeight:true
                    Column{
                        width:parent.width;anchors.verticalCenter:parent.verticalCenter;spacing:3
                        Text{
                            id:summary;width:parent.width
                            text:entry.modelData.image?"截图  ·  "+entry.modelData.text.slice(5,13)+"  "+entry.modelData.text.slice(14,16)+":"+entry.modelData.text.slice(16,18)
                                :entry.link?entry.link[1]:entry.previewText
                            textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:entry.link?1:2
                            elide:Text.ElideRight;color:root.localColors.ink;font.pixelSize:root.slim?13:14;lineHeight:1.15
                        }
                        Text{
                            width:parent.width;visible:!!entry.link
                            text:entry.pathText+(entry.link && /[?#]/.test(entry.link[2]||"")?" …":"")
                            textFormat:Text.PlainText;elide:Text.ElideRight;color:root.localColors.secondary;font.pixelSize:12
                        }
                    }
                    HoverHandler{cursorShape:Qt.PointingHandCursor}
                    TapHandler{onTapped:if(!entry.sorting){root.current=entry.modelData;preview.open()}}
                }
                RowLayout{
                    spacing:2
                    PinDrag{visible:!root.slim;pinKind:"clip";key:entry.modelData.text;Layout.preferredWidth:30;objectName:"historyDesktopPin"}
                    KeepButton{visible:!root.slim;quiet:true;compact:true;implicitHeight:30;value:entry.modelData.text;Layout.preferredWidth:30;font.pixelSize:17}
                    MoveGrip{rail:entry.sortingRail;objectName:"historyActionGrip"+entry.index;bookmarkNumber:root.localColors===Theme.miniColors?entry.index+1:0;Layout.preferredWidth:28}
                    GlassButton{quiet:true;objectName:"historyCopy";text:"复制";accent:false;Layout.preferredWidth:42;font.pixelSize:12;implicitHeight:30;onClicked:if(backend.copyClip(entry.modelData.text))confirm()}
                    
                }
            }
        }
    }
    GlassDialog {
        id:preview;parent:Overlay.overlay;anchors.centerIn:parent;width:Math.min(510,parent.width-36);height:Math.min(450,parent.height-36);modal:true;title:"剪贴板"
        onOpened:tags.text=root.current.tags.join(",")
        ColumnLayout{
            anchors.fill:parent
            Image{visible:!!root.current.image;source:preview.visible?(root.current.image||""):"";sourceSize.width:900;cache:false;Layout.fillWidth:true;Layout.fillHeight:true;fillMode:Image.PreserveAspectFit}
            ScrollView{id:entryScroll;visible:!root.current.image;Layout.fillWidth:true;Layout.fillHeight:true;RecordArea{viewport:entryScroll.contentItem;text:root.current.text||"";textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;readOnly:true;selectByMouse:true}}
            RowLayout{
                GlassField{id:tags;Layout.fillWidth:true;placeholderText:"置顶后按标签分组，逗号分隔"}
                GlassButton{text:"保存标签";onClicked:{backend.tools.tag("clip",root.current.text,tags.text);preview.close()}}
            }
            Flow{
                Layout.fillWidth:true;spacing:6
ActionShelf{label:"内容操作"
                GlassButton{text:"钉到桌面";tone:GlassButton.Post;onClicked:{let row=root.current;preview.close();root.post(row)}}
                GlassButton{text:"AI 处理";visible:!root.current.image;enabled:!backend.assistant.busy;onClicked:{preview.close();clipAssistant.begin(root.current.text)}}
                GlassButton{text:"提取文字";visible:!!root.current.image;enabled:!backend.assistant.busy;onClicked:{preview.close();clipAssistant.begin("",11,root.current.text)}}
                GlassButton{text:"图片识别";visible:!!root.current.image;enabled:!backend.assistant.busy;onClicked:{preview.close();clipAssistant.begin("",10,root.current.text)}}
                GlassButton{text:"裁剪与标注";visible:!!root.current.image;onClicked:{preview.close();picture.begin(root.current)}}
                GlassButton{text:"导出图片";visible:!!root.current.image;onClicked:save.open()}
                GlassButton{text:"转记录";visible:!root.current.image;onClicked:{backend.tools.transfer("notes",root.current.text);preview.close()}}
                GlassButton{text:"转待办";visible:!root.current.image;onClicked:{backend.tools.transfer("tasks",root.current.text);preview.close()}}
                GlassButton{text:"加入常用语";visible:!root.current.image;onClicked:{backend.tools.snippet("","","",root.current.text);preview.close()}}
                GlassButton{text:"粘贴";visible:backend.services.windows;onClicked:{preview.close();backend.services.paste(root.current.text)}}
}
                GlassButton{text:"关闭";onClicked:preview.close()}
            }
        }
    }
    GlassDialog {
        id:toTasks;implicitWidth:390;parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        title:"将 "+root.chosen.length+" 条内容转为待办？"
        contentItem:Label{text:"每条一项，跳过重复的未完成待办。\n保留剪贴板原文。已开启同步时，新增待办会同步。";color:root.localColors.ink}
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(backend.tools.clipsToTasks(root.chosen))root.chosen=[]
    }
    GlassDialog {
        id:remove;modal:true;parent:Overlay.overlay;anchors.centerIn:parent
        title:"删除选中的剪贴板历史？";standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(backend.tools.batch(root.chosen,"删除剪贴"))root.chosen=[]
    }
    FileDialog{id:save;fileMode:FileDialog.SaveFile;defaultSuffix:"png";onAccepted:backend.tools.exportImage(root.current.text,selectedFile)}
}
