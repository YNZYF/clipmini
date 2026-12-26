import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
ScrollView {
    id:root
    signal manageArchive()
    signal showRecovery()
    clip:true
    contentWidth:availableWidth
    property var prefs:{
        let raw=backend.tools.prefs, displays=backend.tools.screens
        return Object.assign({},raw,{edge:backend.tools.screenAt(-99999,0).edge})
    }
    property var service:backend.services
    readonly property bool dockSizeAdjusting: dockSizeSlider.pressed
    readonly property real dockSizeValue: dockSizeSlider.value
    readonly property real tabPreview:tabLevel.pressed?tabLevel.level:-1
    readonly property real panelPreview:panelLevel.pressed?panelLevel.level:-1
    component TypeCard:Rectangle{
        id:card
        required property bool mini
        readonly property string prefix:mini?"mini":"journal"
        readonly property int defaultSize:mini?15:17
        readonly property int defaultGap:mini?138:158
        Layout.fillWidth:true;Layout.preferredWidth:280;Layout.minimumWidth:0
        implicitHeight:stack.implicitHeight+24
        color:Theme.card;radius:16;border.color:Theme.stroke
        function commit(key:string,n:int){
            if(root.prefs[key]===Math.round(n))return
            let d={};d[key]=n;backend.tools.configure(d)
        }
        ColumnLayout{
            id:stack;anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top;anchors.margins:12;spacing:6
            RowLayout{
                Label{text:card.mini?"迷你速记":"今日记录";font.bold:true;font.pixelSize:15;color:Theme.ink;Layout.fillWidth:true}
                GlassButton{quiet:true;text:"恢复默认";objectName:card.prefix+"Reset"
                    onClicked:{let d={};d[card.prefix+"_size"]=card.defaultSize;d[card.prefix+"_gap"]=card.defaultGap;d[card.prefix+"_space"]=card.mini?7:8;d[card.prefix+"_numbers"]=true;d[card.prefix+"_rules"]=true;backend.tools.configure(d)}}
            }
            RowLayout{
                Label{text:"字号";color:Theme.secondary}
                Slider{
                    id:sizeBar;objectName:card.prefix+"_size";Layout.fillWidth:true;Layout.minimumWidth:40
                    from:12;to:28;stepSize:1;snapMode:Slider.SnapAlways;value:root.prefs[objectName]
                    onPressedChanged:if(!pressed)card.commit(objectName,value)
                    onMoved:if(!pressed)card.commit(objectName,value)
                }
                Label{text:Math.round(sizeBar.value)+" px";Layout.preferredWidth:54;horizontalAlignment:Text.AlignRight;color:Theme.accent}
            }
            RowLayout{
                Label{text:"记录内行距";color:Theme.secondary}
                Slider{
                    id:gapBar;objectName:card.prefix+"_gap";Layout.fillWidth:true;Layout.minimumWidth:40
                    from:100;to:220;stepSize:1;snapMode:Slider.SnapAlways;value:root.prefs[objectName]
                    onPressedChanged:if(!pressed)card.commit(objectName,value)
                    onMoved:if(!pressed)card.commit(objectName,value)
                }
                Label{text:(gapBar.value/100).toFixed(2)+" 倍";Layout.preferredWidth:54;horizontalAlignment:Text.AlignRight;color:Theme.accent}
            }
            RowLayout{
                Label{text:"记录间距";color:Theme.secondary}
                Slider{
                    id:spaceBar;objectName:card.prefix+"_space";Layout.fillWidth:true;Layout.minimumWidth:40
                    from:0;to:36;stepSize:1;snapMode:Slider.SnapAlways;value:root.prefs[objectName]
                    onPressedChanged:if(!pressed)card.commit(objectName,value)
                    onMoved:if(!pressed)card.commit(objectName,value)
                }
                Label{text:Math.round(spaceBar.value)+" px";Layout.preferredWidth:54;horizontalAlignment:Text.AlignRight;color:Theme.accent}
            }
            RowLayout{
                Label{text:"序号";color:Theme.ink}
                GlassSwitch{id:numbers;objectName:card.prefix+"_numbers";checked:root.prefs[objectName];onClicked:{let d={};d[objectName]=checked;backend.tools.configure(d)}}
                Item{Layout.fillWidth:true}
                Label{text:"分隔线";color:Theme.ink}
                GlassSwitch{id:rules;objectName:card.prefix+"_rules";checked:root.prefs[objectName];onClicked:{let d={};d[objectName]=checked;backend.tools.configure(d)}}
            }
            Rectangle{
                Layout.fillWidth:true;implicitHeight:Math.max(138,preview.contentHeight+36);color:Theme.paper;radius:12;clip:true
                RecordArea{
                    id:preview;objectName:card.prefix+"Preview";anchors.fill:parent;viewport:null;readOnly:true;activeFocusOnPress:false
                    snippets:true;compactPage:card.mini;background:null;wrapMode:TextEdit.Wrap
                    font.pixelSize:Math.round(sizeBar.value);gapPercent:Math.round(gapBar.value)
                    entrySpace:Math.round(spaceBar.value);showNumbers:numbers.checked;showRules:rules.checked
                    text:"整理今天的选品清单，确认供应商发货时间\n跟进样品进度"
                }
            }
        }
    }
    component OpacityLine:RowLayout{
        required property string pref
        required property string title
        property alias pressed:slider.pressed
        readonly property real level:slider.value
        Layout.fillWidth:true
        Label{text:parent.title;Layout.fillWidth:true;color:Theme.ink}
        Slider{
            id:slider;objectName:parent.pref+"Slider"
            Layout.preferredWidth:Math.min(236,root.width*.38)
            from:parent.pref==="opacity"?40:10;to:100;stepSize:0;snapMode:Slider.NoSnap
            value:root.prefs[parent.pref]
            function commit(){
                let d={};d[parent.pref]=Math.round(value*10)/10
                if(d[parent.pref]!==root.prefs[parent.pref])backend.tools.configure(d)
            }
            onPressedChanged:if(!pressed)commit()
            onMoved:if(!pressed)commit()
        }
        Label{text:slider.value.toFixed(1)+"%";Layout.preferredWidth:57;horizontalAlignment:Text.AlignRight;color:Theme.accent}
    }
    property string expandedGroup:""
    component Fold:Rectangle{
        id:sectionCard
        required property string title
        required property string hint
        readonly property bool unfolded:root.expandedGroup===title
        default property alias body:rows.data
        Layout.fillWidth:true;implicitHeight:unfolded?rows.implicitHeight+78:51
        radius:15;color:Theme.card;border.color:unfolded?Theme.ring:Theme.stroke
        property Item header:Button{
            parent:sectionCard;objectName:"group"+sectionCard.title
            width:sectionCard.width;height:51
            Accessible.name:sectionCard.title
            background:Rectangle{radius:15;color:parent.hovered||sectionCard.unfolded?Theme.hoverTint:"transparent"}
            contentItem:RowLayout{
                spacing:12
                Label{text:sectionCard.title;leftPadding:10;font.pixelSize:15;font.bold:true;color:Theme.ink}
                Label{text:sectionCard.hint;Layout.fillWidth:true;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:12}
                Label{text:"›";font.pixelSize:23;color:Theme.accent;rotation:sectionCard.unfolded?90:0;Layout.rightMargin:12
                    Behavior on rotation{NumberAnimation{duration:Theme.motion?140:0}}}
            }
            onClicked:{
                root.expandedGroup=sectionCard.unfolded?"":sectionCard.title
                Qt.callLater(()=>root.contentItem.contentY=Math.max(0,Math.min(sectionCard.y,root.contentItem.contentHeight-root.availableHeight)))
            }
        }
        property Item stripes:Item{
            parent:sectionCard;width:sectionCard.width;height:sectionCard.height;visible:sectionCard.unfolded;z:0
            Repeater{
                model:rows.children
                Rectangle{
                    required property var modelData
                    visible:modelData.visible&&modelData.height>0
                    x:8;width:sectionCard.width-16;y:rows.y+modelData.y-5;height:modelData.height+10;radius:9
                    color:over.hovered?Theme.hoverTint:Qt.rgba(Theme.ink.r,Theme.ink.g,Theme.ink.b,.025)
                    HoverHandler{id:over}
                    Rectangle{anchors.bottom:parent.bottom;width:parent.width;height:1;color:Theme.outline;opacity:.5}
                }
            }
        }
        property Item groupBody:ColumnLayout{
            id:rows;parent:sectionCard;x:17;y:63;width:sectionCard.width-34;spacing:14
            visible:sectionCard.unfolded
        }
    }
    ColumnLayout {
        width:root.availableWidth-14; spacing:10
        Fold{title:"记录排版";hint:"今日记录 · 迷你速记 · 实时预览"
        GridLayout{
            Layout.fillWidth:true;columns:root.availableWidth>=650?2:1;columnSpacing:12;rowSpacing:10
            TypeCard{mini:false}
            TypeCard{mini:true}
        }
        }
        Fold{title:"左滑与拖动";hint:"主窗与速记共用 · 自定义常用操作"
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12
            text:"左滑显示快捷操作，右键查看全部。按住整行拖动排序，Esc 取消。按住 Shift 拖选文字。"}
        RowLayout{
            Label{text:"在记录正文中优先选择文字";Layout.fillWidth:true}
            GlassSwitch{checked:root.prefs.select_first;onClicked:backend.tools.configure({select_first:checked})}
        }
        Repeater{
            model:[
                ["note","今日记录",["复制","转待办","转备忘录","贴桌面","查看关联","AI","专注"]],
                ["task","待办事项",["编辑","明天","专注","贴桌面","复制","转记录","转备忘录","查看关联"]],
                ["clip","剪贴板",["复制","收藏","转待办","转记录","转备忘录","贴桌面"]],
                ["paper","灵感和备忘录",["复制","转待办","转记录","查看关联","贴桌面"]],
                ["memory","记忆窗格",["复制","转待办","转记录","转备忘录","贴桌面"]]
            ]
            RowLayout{
                required property var modelData
                id:setting
                Label{Layout.fillWidth:true;text:setting.modelData[1]}
                GlassButton{
                    text:(root.prefs.swipe_actions[setting.modelData[0]]||setting.modelData[2][0])+"   ﹀"
                    Layout.preferredWidth:128
                    onClicked:options.open()
                    GlassMenu{id:options;implicitWidth:140
                        Repeater{
                            model:setting.modelData[2]
                            GlassMenuItem{
                                required property string modelData
                                implicitHeight:32;text:modelData
                                onTriggered:{
                                    let updated=Object.assign({},root.prefs.swipe_actions)
                                    updated[setting.modelData[0]]=modelData
                                    backend.tools.configure({swipe_actions:updated})
                                }
                            }
                        }
                    }
                }
            }
        }
        GlassButton{text:"恢复默认操作";quiet:true;onClicked:backend.tools.configure({swipe_actions:{},select_first:false})}
        }
        Fold{title:"键盘快捷键";hint:"主窗 · 速记 · 剪贴板 · 截图"
        ShortcutRecorder{visible:root.service.windows;Layout.fillWidth:true}
        RowLayout{
            visible:root.service.windows
            Label{text:"唤起快捷键直接展开悬浮窗";Layout.fillWidth:true}
            GlassSwitch{checked:root.prefs.hotkey_panel;onClicked:backend.tools.configure({hotkey_panel:checked})}
        }
        ShortcutRecorder{mini:true;visible:root.service.windows;Layout.fillWidth:true}
        ShortcutRecorder{clip:true;visible:root.service.windows;Layout.fillWidth:true}
        ShortcutRecorder{spark:true;visible:root.service.windows;Layout.fillWidth:true}
        ShortcutRecorder{screenshot:true;visible:root.service.windows;Layout.fillWidth:true}
        Label{text:"区域提字 Ctrl+Alt+X";color:Theme.secondary;font.pixelSize:12;Layout.fillWidth:true}
        Label{text:"剪贴板、待办和截图可钉在桌面，最多 20 个，贴签数据仅本机保存。";color:Theme.secondary;font.pixelSize:12;wrapMode:Text.Wrap;Layout.fillWidth:true}
        }
        Fold{title:"主题与背景";hint:"配色 · 壁纸 · 动效"
        RowLayout{
            Layout.fillWidth:true
            Label{text:"主题";Layout.fillWidth:true}
            Repeater{
                model:["青花","敦煌","松烟","杏茶","暮紫","跟随系统"]
                GlassButton{
                    required property int index
                    required property string modelData
                    text:modelData;leftPadding:7;rightPadding:7
                    property string keyName:["浅色","深色","松烟","杏茶","暮紫","跟随系统"][index]
                    accent:root.prefs.appearance===keyName || (index===0 && root.prefs.appearance==="暖色")
                    onClicked:if(!accent)backend.tools.configure({appearance:keyName})
                }
            }
        }
        RowLayout{
            Layout.fillWidth:true
            Label{text:"背景效果";Layout.fillWidth:true}
            GlassChoice{
                objectName:"backgroundEffect"
                Layout.preferredWidth:202
                model:["静态纹样"].concat(Theme.effects)
                currentIndex:root.prefs.background==="图片"?-1:root.prefs.background==="默认"?0:Theme.effectIndex+1
                displayText:currentIndex<0?"我的图片":currentText
                onActivated:index=>{
                    if(!index)backend.tools.configure({background:"默认"})
                    else backend.tools.configure({background:"液态",flow_effect:index-1})
                }
            }
        }
        RowLayout{
            Layout.fillWidth:true
            Label{text:"液态强度";Layout.fillWidth:true}
            Repeater{
                model:["关","弱","强"]
                GlassButton{
                    required property int index
                    required property string modelData
                    text:modelData
                    objectName:"flowLevel"+index
                    enabled:root.prefs.background!=="图片"
                    accent:index===(root.prefs.background==="液态"?Theme.flowStrength:0)
                    onClicked:backend.tools.configure({background:index?"液态":root.prefs.background,flow_strength:index})
                }
            }
        }
        RowLayout{
            Layout.fillWidth:true
            GlassButton{text:"静态纹样";accent:root.prefs.background==="默认";Layout.fillWidth:true;onClicked:backend.tools.configure({background:"默认"})}
            GlassButton{objectName:"flowChoice";text:"动态液态";accent:root.prefs.background==="液态";Layout.fillWidth:true;onClicked:backend.tools.configure({background:"液态",flow_strength:Theme.flowStrength||1})}
            GlassButton{text:"我的图片";accent:root.prefs.background==="图片";Layout.fillWidth:true
                onClicked:if(backend.tools.wallpaperUrl.toString())backend.tools.configure({background:"图片"});else chooser.open()}
            GlassButton{text:"选图…";onClicked:chooser.open()}
        }
        FileDialog{
            id:chooser;title:"选择本机背景";nameFilters:["背景图片 (*.jpg *.jpeg *.png *.webp)"]
            onAccepted:if(!backend.tools.chooseWallpaper(selectedFile))backend.tools.message("无法读取图片，请选用 4800 万像素以内的本地图片")
        }
        RowLayout{
            visible:root.prefs.background==="图片"
            Label{text:backend.tools.wallpaperUrl.toString()?"图片遮罩":"背景丢失，请重新选图";Layout.fillWidth:true}
            Slider{id:veil;from:20;to:90;stepSize:1;value:root.prefs.veil;onPressedChanged:if(!pressed)backend.tools.configure({veil:Math.round(value)})}
            Label{text:Math.round(veil.value)+"%"}
        }
        RowLayout {
            Label{text:"减少动效";Layout.fillWidth:true}
            GlassSwitch {checked:root.prefs.reduce_motion;onClicked:backend.tools.configure({reduce_motion:checked})}
        }
        }
        Fold{title:"浮标与透明度";hint:"悬浮形象 · 大小 · 玻璃效果"
        OpacityLine{id:tabLevel;pref:"tab_opacity";title:"贴边标签不透明度"}
        OpacityLine{id:panelLevel;pref:"opacity";title:"悬浮窗不透明度"}
        RowLayout {
            Label{text:"玻璃效果 · 折射强度";Layout.fillWidth:true}
            Slider {from:1;to:28;stepSize:1;value:root.prefs.strength;enabled:root.prefs.glass;onPressedChanged:if(!pressed)backend.tools.configure({strength:Math.round(value)})}
            GlassSwitch {checked:root.prefs.glass;onClicked:backend.tools.configure({glass:checked})}
        }
        RowLayout {
            Label {text:"真实桌面折射";Layout.fillWidth:true}
            GlassSwitch {
                checked:root.prefs.desktop
                enabled:backend.desktop.supported && root.prefs.glass
                onClicked:backend.tools.configure({desktop:checked})
            }
        }
        Label {
            Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.secondary
            text:!backend.desktop.supported?"需要 Windows 10 2004 或更新版本。":!root.prefs.glass?"请先打开下方的玻璃效果。":"仅在悬浮窗展开时读取背后区域，不保存、不上传。截图、录屏和屏幕共享时，悬浮窗可能不可见，背后内容可能露出。"
        }
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;text:"关闭主窗后只显示贴边浮标。要结束程序，请点「退出轻延」。"}
        Label { text:"贴边浮标"; color:Theme.ink; font.bold:true }
        GridLayout {
            Layout.fillWidth:true
            columns:5
            rowSpacing:6
            columnSpacing:6
            Repeater {
                model:["cloud","cat","bunny","star","panda","frog","penguin","ghost","peach","text"]
                delegate:AbstractButton {
                    id:option
                    required property string modelData
                    required property int index
                    objectName:"dockChoice_"+modelData
                    text:["微笑云","小橘猫","桃桃兔","眨眼星","团团熊","青豆蛙","冰冰鹅","小幽灵","蜜桃酱","经典文字"][index]
                    readonly property bool chosen:root.prefs.dock_face===modelData
                    Accessible.name:text
                    Accessible.checked:chosen
                    Accessible.role:Accessible.RadioButton
                    Layout.fillWidth:true
                    Layout.preferredWidth:80
                    Layout.preferredHeight:68
                    padding:0
                    hoverEnabled:true
                    onClicked:if(!chosen)backend.tools.configure({dock_face:modelData})
                    background:Rectangle {
                        radius:13;antialiasing:true
                        color:option.chosen?(Theme.dark?"#453b30":"#deedff"):option.hovered?Theme.sheet:Theme.mist
                        border.width:option.chosen || option.visualFocus?2:1
                        border.color:option.chosen || option.visualFocus?(Theme.dark?Theme.gold:Theme.cobalt):Theme.stroke
                    }
                    contentItem:Column {
                        topPadding:5
                        Item {
                            width:parent.width;height:38
                            DockFace {anchors.centerIn:parent;visible:option.modelData!=="text";kind:option.modelData;happy:option.hovered;motion:!root.prefs.reduce_motion;idle:false}
                            Rectangle {
                                visible:option.modelData==="text"
                                anchors.centerIn:parent;width:54;height:29;radius:15
                                color:Theme.sheet;border.color:Theme.stroke
                                Label {anchors.centerIn:parent;text:"记录";font.bold:true;font.pixelSize:12;color:Theme.ink}
                            }
                        }
                        Label {
                            anchors.horizontalCenter:parent.horizontalCenter
                            text:option.text;font.pixelSize:12;font.bold:option.chosen
                            color:option.chosen?(Theme.dark?Theme.gold:Theme.cobalt):Theme.secondary
                        }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth:true
            spacing:12
            Rectangle {
                Layout.preferredWidth:144
                Layout.preferredHeight:98
                radius:14;antialiasing:true;color:Theme.mist;border.color:Theme.stroke
                Column {
                    anchors.centerIn:parent
                    spacing:2
                    Item {
                        width:132;height:76
                        Rectangle {
                            visible:root.prefs.dock_face==="text"
                            anchors.centerIn:parent
                            width:Math.round(58*dockSizeSlider.value/100)
                            height:Math.round(36*dockSizeSlider.value/100)
                            radius:height/2;antialiasing:true
                            color:Theme.sheet;border.color:Theme.stroke
                            Label {anchors.centerIn:parent;text:"记录";font.bold:true;font.pixelSize:Math.round(13*dockSizeSlider.value/100);color:Theme.ink}
                        }
                        DockFace {
                            objectName:"dockSizePreview"
                            anchors.centerIn:parent
                            visible:root.prefs.dock_face!=="text"
                            kind:root.prefs.dock_face
                            sizeFactor:dockSizeSlider.value/100
                            happy:previewHover.hovered
                            motion:!root.prefs.reduce_motion
                            idle:false
                            HoverHandler{id:previewHover}
                        }
                    }
                    Label {anchors.horizontalCenter:parent.horizontalCenter;text:"实时预览";font.pixelSize:11;color:Theme.secondary}
                }
            }
            ColumnLayout {
                Layout.fillWidth:true
                spacing:4
                RowLayout {
                    Layout.fillWidth:true
                    Label {text:"浮标大小";font.bold:true;color:Theme.ink;Layout.fillWidth:true}
                    Label {text:Math.round(dockSizeSlider.value)+"%";color:Theme.ink;font.bold:true;objectName:"dockSizeValue"}
                    GlassButton {text:"恢复默认";onClicked:backend.tools.configure({dock_size:100});enabled:dockSizeSlider.value!==100;objectName:"dockSizeReset"}
                }
                Slider {
                    id:dockSizeSlider
                    objectName:"dockSizeSlider"
                    Accessible.name:"浮标大小"
                    Layout.fillWidth:true
                    from:75;to:200;stepSize:5
                    snapMode:Slider.SnapAlways
                    value:root.prefs.dock_size
                    function saveSize(){
                        if(Math.round(value)!==root.prefs.dock_size)
                            backend.tools.configure({dock_size:Math.round(value)})
                    }
                    onPressedChanged:if(!pressed)saveSize()
                    onMoved:if(!pressed)saveSize()
                }
                RowLayout {
                    Layout.fillWidth:true
                    Label {text:"75%";font.pixelSize:11;color:Theme.secondary}
                    Item {Layout.fillWidth:true}
                    Label {text:Math.round(58*dockSizeSlider.value/100)+" × "+Math.round(36*dockSizeSlider.value/100)+" px";font.pixelSize:11;color:Theme.secondary}
                    Item {Layout.fillWidth:true}
                    Label {text:"200%";font.pixelSize:11;color:Theme.secondary}
                }
            }
        }
        }
        Fold{title:"窗口与停靠";hint:"启动 · 屏幕 · 吸附与隐藏"
        RowLayout {
            Label{text:"启动时只显示贴边标签";Layout.fillWidth:true}
            GlassSwitch {checked:root.prefs.start_docked;onClicked:backend.tools.configure({start_docked:checked})}
        }
        RowLayout {
            Label {text:"停靠屏幕";Layout.fillWidth:true}
            GlassChoice {
                id:monitor
                Layout.preferredWidth:244
                model:[{name:"",label:"跟随主屏"}].concat(backend.tools.screens)
                textRole:"label";valueRole:"name"
                currentIndex:model.findIndex(s=>s.name===root.prefs.screen)
                displayText:currentIndex<0?"已断开 · 暂用主屏":currentText
                onActivated:backend.tools.configure({screen:currentValue})
            }
        }
        GlassButton {text:"将悬浮窗移回主屏";onClicked:backend.tools.configure({screen:"",offset:85,edge:"right",width:424,height:560})}
        Repeater {
            model:[
                ["吸附位置","edge",["右侧","左侧","顶部","底部"],["right","left","top","bottom"]],
                ["展开方式","activation",["悬停或点击","仅点击"]],
                ["悬停展开","hover_ms",["250 ms","350 ms","650 ms"],[250,350,650]],
                ["迷你悬停后移开","mini_leave_ms",["立即","120 ms","250 ms","沿用隐藏时间"],[0,120,250,-1]],
                ["离开后隐藏","hide_ms",["0.8 秒","1.25 秒","2.5 秒","5 秒"],[800,1250,2500,5000]]
            ]
            delegate:RowLayout {
                required property var modelData
                Layout.fillWidth:true
                Label{text:modelData[0];Layout.fillWidth:true}
                GlassChoice{
                    property var values:modelData[3]||modelData[2]
                    model:modelData[2];Layout.preferredWidth:155
                    currentIndex:values.indexOf(modelData[1]==="retention"?backend.retention:root.prefs[modelData[1]])
                    onActivated:{
                        if(modelData[1]==="retention") backend.setRetention(values[currentIndex])
                        else {let v={};v[modelData[1]]=values[currentIndex];backend.tools.configure(v)}
                    }
                }
            }
        }
        RowLayout{visible:root.service.windows;Label{text:"开机启动";Layout.fillWidth:true} GlassSwitch {checked:root.service.autostart;onClicked:root.service.startup(checked)}}
        }
        Fold{title:"隐私与同步";hint:"运行模式 · 设备配对"
        RowLayout {
            Label { text:"隐私与联网";font.bold:true;font.pixelSize:16;color:Theme.ink;Layout.fillWidth:true }
            GlassButton { objectName:"modeOffline";text:"离线版";accent:backend.offline;onClicked:backend.setPrivacyMode("offline") }
            GlassButton { objectName:"modeLocal";text:"本机版";accent:backend.privacyMode==="local";onClicked:backend.setPrivacyMode("local") }
            GlassButton { objectName:"modeSync";text:"同步版";accent:backend.privacyMode==="sync";onClicked:if(!accent)syncConsent.open() }
        }
        Label {
            Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12
            text:backend.offline?"仅在本机保存。已关闭云同步、在线 AI、在线翻译和更新检查。":
                backend.privacyMode==="local"?"不上传记录。可检查更新，使用在线 AI 时会发送所选内容。":
                "配对后自动同步记录、页面和待办。剪贴板、API 密钥留在本机。"
        }
        RowLayout{
            visible:backend.privacyMode==="sync"
            Label{text:"同步管理";color:Theme.ink;Layout.fillWidth:true}
            ActionShelf{label:"同步管理"
            GlassButton{text:"导入配对";onClicked:pair.open()}
            GlassButton{text:"立即同步";onClicked:backend.syncNow()}
            GlassButton{text:"暂停同步";onClicked:backend.tools.disconnectSync()}
            GlassButton{text:"同步诊断";onClicked:syncPanel.open()}
            }
        }
        Label {visible:!!backend.errorText;text:backend.errorText;color:Theme.warning;wrapMode:Text.Wrap;Layout.fillWidth:true}
        }
        Fold{title:"剪贴板与提醒";hint:"记录保留 · 提醒间隔 · 日报"
        RowLayout{Label{text:"自动记录剪贴板";Layout.fillWidth:true} GlassSwitch {checked:!backend.paused;onClicked:backend.pauseCapture()}}
        RowLayout{
            Label{text:"跳过疑似验证码、密钥和密码";Layout.fillWidth:true}
            GlassSwitch{checked:root.prefs.sensitive_filter;onClicked:backend.tools.configure({sensitive_filter:checked})}
        }
        Repeater {
            model:[
                ["未置顶图片保留","retention",["1 天","3 天","7 天","15 天","30 天","60 天","90 天","不清理"],[1,3,7,15,30,60,90,0]]
            ]
            delegate:RowLayout {
                required property var modelData
                Layout.fillWidth:true
                Label{text:modelData[0];Layout.fillWidth:true}
                GlassChoice{
                    property var values:modelData[3]||modelData[2]
                    model:modelData[2];Layout.preferredWidth:155
                    currentIndex:values.indexOf(modelData[1]==="retention"?backend.retention:root.prefs[modelData[1]])
                    onActivated:{
                        if(modelData[1]==="retention") backend.setRetention(values[currentIndex])
                        else {let v={};v[modelData[1]]=values[currentIndex];backend.tools.configure(v)}
                    }
                }
            }
        }
        Label{Layout.fillWidth:true;text:"记忆窗格的收藏独立保存在本机，不受图片保留天数影响。";color:Theme.secondary;wrapMode:Text.Wrap;font.pixelSize:12}
        Repeater {
            model:[
                ["未处理提醒重复间隔","nag_minutes",["不重复","5 分钟","15 分钟","30 分钟","60 分钟"],[0,5,15,30,60]]
            ]
            delegate:RowLayout {
                required property var modelData
                Layout.fillWidth:true
                Label{text:modelData[0];Layout.fillWidth:true}
                GlassChoice{
                    property var values:modelData[3]||modelData[2]
                    model:modelData[2];Layout.preferredWidth:155
                    currentIndex:values.indexOf(modelData[1]==="retention"?backend.retention:root.prefs[modelData[1]])
                    onActivated:{
                        if(modelData[1]==="retention") backend.setRetention(values[currentIndex])
                        else {let v={};v[modelData[1]]=values[currentIndex];backend.tools.configure(v)}
                    }
                }
            }
        }
        Repeater {
            model:[
                ["日报预览（手动发送）","report_time",["关闭","17:00","18:00","20:00","22:00"],["","17:00","18:00","20:00","22:00"]]
            ]
            delegate:RowLayout {
                required property var modelData
                Layout.fillWidth:true
                Label{text:modelData[0];Layout.fillWidth:true}
                GlassChoice{
                    property var values:modelData[3]||modelData[2]
                    model:modelData[2];Layout.preferredWidth:155
                    currentIndex:values.indexOf(modelData[1]==="retention"?backend.retention:root.prefs[modelData[1]])
                    onActivated:{
                        if(modelData[1]==="retention") backend.setRetention(values[currentIndex])
                        else {let v={};v[modelData[1]]=values[currentIndex];backend.tools.configure(v)}
                    }
                }
            }
        }
        }
        Fold{title:"AI 与翻译";hint:"工具栏 · 对话历史 · 划词翻译"
        Repeater{
            model:[["图片进入剪贴板后显示 AI 工具栏","image_bar"],["复制文字后显示翻译工具栏","text_bar"],
                   ["AI 流式输出","ai_stream"],["保存本机 AI 文字对话","ai_history"]]
            delegate:RowLayout{
                required property var modelData
                Layout.fillWidth:true
                Label{text:modelData[0];Layout.fillWidth:true}
                GlassSwitch{checked:root.prefs[modelData[1]];onClicked:{let option={};option[modelData[1]]=checked;backend.tools.configure(option)}}
            }
        }
        Label{text:"历史仅保存文字。关闭后停止新增，已有内容可在 AI 助手的历史中清空。";Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12}
        RowLayout{
            visible:root.service.windows
            Label{text:"跨应用选词翻译  Ctrl+Alt+T";Layout.fillWidth:true}
            GlassSwitch{enabled:!backend.offline;checked:!backend.offline && root.service.translationActive;onClicked:root.service.setTranslation(checked)}
        }
        RowLayout{
            Label{text:"向兼容接口请求流式 Token 用量";Layout.fillWidth:true}
            GlassSwitch{checked:root.prefs.usage_detail;onClicked:backend.tools.configure({usage_detail:checked})}
        }
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.secondary;text:backend.assistant.chat.storage}
        }
        Fold{title:"备份与更新";hint:"数据备份 · 日志 · 版本更新"
        RowLayout{
            Label{text:"本机数据";color:Theme.ink;Layout.fillWidth:true}
            GlassButton{text:"完整备份与恢复";accent:true;onClicked:root.manageArchive()}
            GlassButton{text:"恢复中心";onClicked:root.showRecovery()}
        }
        RowLayout{
            Label{text:"旧版记录备份与日志";color:Theme.ink;Layout.fillWidth:true}
            ActionShelf{label:"备份与日志"
            GlassButton{text:"导出记录 JSON";onClicked:backend.tools.backup()}
            GlassButton{text:"合并记录 JSON";onClicked:restore.open()}
            GlassButton{text:"打开日志";onClicked:backend.openLogs()}
            }
        }
        RowLayout{enabled:!backend.offline;Label{text:"正式版自动更新";Layout.fillWidth:true} GlassSwitch {checked:root.service.autoUpdate;onClicked:root.service.auto(checked)} GlassButton{text:root.service.updateLabel;onClicked:root.service.check()}}
        RowLayout {
            Label {text:"手动更新";Layout.fillWidth:true;color:Theme.ink}
            GlassButton {objectName:"manualDownload";text:"下载最新版";accent:true;enabled:!backend.offline
                onClicked:if(!backend.downloadInstaller())linkStatus.text="浏览器未打开，请复制链接"
            }
            GlassButton {text:"复制链接";onClicked:{backend.copyInstallerUrl();linkStatus.text="已复制安装版链接";resetLink.restart()}}
        }
        Label {
            id:linkStatus;Layout.fillWidth:true;color:Theme.secondary;font.pixelSize:12;wrapMode:Text.WrapAnywhere
            text:backend.installerUrl
            Timer {id:resetLink;interval:2200;onTriggered:linkStatus.text=backend.installerUrl}
        }
        }
        SyncPanel{id:syncPanel}
    }
    GlassDialog {
        id:syncConsent;objectName:"syncConsent";parent:Overlay.overlay;anchors.centerIn:parent;modal:true;width:370
        title:"开启同步版？";standardButtons:Dialog.Ok|Dialog.Cancel
        contentItem:Label {wrapMode:Text.Wrap;color:Theme.ink
            text:"确认后，已配对的设备将立即同步本机已有和后续的记录、标签、页面与待办。未配对时需要先导入配对文件。\n\n切回离线版或本机版可停止后续同步，已上传的数据不会自动删除。"
        }
        onAccepted:backend.setPrivacyMode("sync")
    }
    FileDialog{id:pair;title:"选择配对文件";nameFilters:["JSON (*.json)"];onAccepted:backend.pairFile(selectedFile)}
    FileDialog{id:restore;title:"合并缺失的记录、待办和常用语";nameFilters:["JSON (*.json)"];onAccepted:backend.tools.restore(selectedFile)}
}
