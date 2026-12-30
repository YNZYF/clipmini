import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Item {
    id: root
    objectName: "conversionPage"
    property var converter: backend.conversion
    property string category: "quick"
    readonly property bool quick:category==="quick"
    readonly property bool advanced:category!=="quick"&&category!=="history"
    property string selectedAction: ""
    property string selectedLabel: ""
    property string selectedGroup: ""
    property string selectedHint: ""
    readonly property int totalFormats: converter.catalog.reduce((n,g)=>n+g.actions.length,0)
    readonly property int fileCount: converter.files.length
    readonly property bool selectedReady: converter.choices.some(row=>row.action===selectedAction)
    readonly property var filtered: category==="all" ? converter.catalog : category==="compatible" ?
        converter.catalog.filter(row=>row.available>0).map(row=>({id:row.id,group:row.group,title:row.title,source:row.source,hint:row.hint,available:row.available,actions:row.actions.filter(a=>a.ready)})) :
        converter.catalog.filter(row=>row.id===category)
    readonly property var savedPresets: converter.settings.presets.filter(p=>p.group===selectedGroup)
    function choose(action,group) {
        selectedAction=action.action;selectedLabel=action.label;selectedGroup=group;selectedHint=action.hint
    }
    function setCategory(key) { category=key;scroll.contentItem.contentY=0 }
    function acceptFiles(urls, freshDrag=false){
        // A real new drop always starts its own selection and actual-profile ring.
        // Choosing "添加文件" remains an intentional multi-file batch.
        if(freshDrag||quick){if(!converter.quickUrls(urls)&&converter.files.length)setCategory("compatible")}
        else converter.addUrls(urls)
    }
    Connections{
        target:converter
        function onProfileMatched(profile){
            if(root.advanced&&!root.selectedReady){root.selectedAction="";root.setCategory("compatible")}
        }
    }
    FileDialog {
        id:chooser;title:"选择要在本机转换的文件";fileMode:FileDialog.OpenFiles
        onAccepted:root.acceptFiles(Array.from(selectedFiles).map(x=>String(x)))
    }
    FileDialog{id:officeSelect;title:"选择可信的本机 LibreOffice 程序";nameFilters:["LibreOffice (soffice.exe soffice.com)"];onAccepted:converter.setEngineUrl("office",String(selectedFile))}
    FileDialog{id:hwpSelect;title:"选择可信的本机 rhwp CLI";nameFilters:["rhwp (rhwp.exe)"];onAccepted:converter.setEngineUrl("rhwp",String(selectedFile))}
    FolderDialog{id:folderChooser;title:"选择要打包的本机文件夹";onAccepted:root.acceptFiles([String(selectedFolder)],true)}
    FolderDialog{id:outDir;title:"选择本机输出文件夹";onAccepted:converter.setDirectoryUrl(String(selectedFolder))}
    component SmallLabel: Label {
        color:Theme.secondary;font.pixelSize:11;textFormat:Text.PlainText
    }
    component NumberField: RowLayout {
        id:num
        required property string title
        required property string key
        required property int minimum
        required property int maximum
        spacing:8
        Label{Layout.fillWidth:true;text:num.title;color:Theme.ink;font.pixelSize:13}
        GlassField{
            Layout.preferredWidth:104;inputMethodHints:Qt.ImhDigitsOnly
            text:String(root.converter.settings[num.key])
            validator:IntValidator{bottom:num.minimum;top:num.maximum}
            onEditingFinished:{
                if(acceptableInput){let v={};v[num.key]=Number(text);root.converter.configure(v)}
                else text=String(root.converter.settings[num.key])
            }
        }
    }
    component StringField: RowLayout {
        id:entry
        required property string title
        required property string key
        property string hint:""
        Label{Layout.preferredWidth:102;text:entry.title;color:Theme.ink;font.pixelSize:13}
        GlassField{
            Layout.fillWidth:true;placeholderText:entry.hint;text:String(root.converter.settings[entry.key])
            onEditingFinished:{let v={};v[entry.key]=text;root.converter.configure(v)}
        }
    }
    component ToggleRow: RowLayout {
        id:toggle
        required property string title
        required property string key
        Label{Layout.fillWidth:true;text:toggle.title;color:Theme.ink;font.pixelSize:13}
        GlassSwitch{checked:!!root.converter.settings[toggle.key];onToggled:{let v={};v[toggle.key]=checked;root.converter.configure(v)}}
    }
    component CategoryChip: GlassButton {
        required property string key
        objectName:"formatCategory-"+key
        accent:root.category===key
        quiet:!accent;implicitHeight:31;padding:9
        onClicked:root.setCategory(key)
    }
    component FormatCard: FrostPane {
        id:card
        required property var groupData
        Layout.fillWidth:true;Layout.alignment:Qt.AlignTop
        implicitHeight:body.implicitHeight+28;radius:18
        ColumnLayout {
            id:body;anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top;anchors.margins:14
            spacing:9
            RowLayout {
                Layout.fillWidth:true;spacing:8
                Rectangle {
                    Layout.preferredWidth:35;Layout.preferredHeight:35;radius:11;color:Theme.button;border.color:Theme.outline
                    Label{anchors.centerIn:parent;text:({"image":"IMG","pdf":"PDF","document":"DOC","spreadsheet":"XLS","presentation":"PPT","hangul":"HWP","text":"TXT","data":"CSV","audio":"AUD","video":"VID","archive":"ZIP","subtitle":"CC"})[card.groupData.id]||"FILE";font.pixelSize:12;font.bold:true;color:Theme.accent}
                }
                Label{Layout.fillWidth:true;text:card.groupData.title;font.pixelSize:16;font.weight:Font.DemiBold;color:Theme.ink}
                SmallLabel{text:root.fileCount?card.groupData.available+" 项可用":card.groupData.actions.length+" 项操作";color:Theme.accent}
            }
            SmallLabel {
                Layout.fillWidth:true;text:card.groupData.source;wrapMode:Text.Wrap;font.pixelSize:12
            }
            Flow {
                id:targetFlow
                Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:6
                Repeater {
                    model:card.groupData.actions
                    delegate:GlassButton {
                        required property var modelData
                        objectName:"formatTarget-"+modelData.action
                        text:modelData.label
                        enabled:modelData.engineReady&&(root.fileCount===0||modelData.ready)
                        accent:root.selectedAction===modelData.action
                        implicitHeight:32;padding:9
                        Accessible.name:"转换为 "+modelData.label
                        Accessible.description:modelData.hint+(modelData.reason?"；"+modelData.reason:"")
                        ToolTip.visible:hovered;ToolTip.delay:260;ToolTip.text:modelData.hint+(modelData.reason?" · "+modelData.reason:"")
                        onClicked:root.choose(modelData,card.groupData.group)
                    }
                }
            }
            SmallLabel{Layout.fillWidth:true;text:card.groupData.hint;wrapMode:Text.Wrap;font.pixelSize:11}
        }
    }

    ColumnLayout {
        anchors.fill:parent;spacing:9
        FrostPane {
            id:dropCard
            Layout.fillWidth:true;Layout.preferredHeight:root.quick&&!root.fileCount&&root.height>=480?118:82;radius:20
            border.color:drop.containsDrag?Theme.ring:Theme.outline
            RowLayout {
                anchors.fill:parent;anchors.margins:13;spacing:10
                Rectangle {
                    Layout.preferredHeight:44;Layout.preferredWidth:44;radius:15;color:drop.containsDrag?Theme.highlight:Theme.button
                    border.color:Theme.stroke
                    Canvas {
                        anchors.centerIn:parent;width:25;height:25;antialiasing:true
                        property color ink:Theme.accent
                        onInkChanged:requestPaint()
                        onPaint:{
                            let c=getContext("2d");c.reset();c.strokeStyle=ink;c.lineWidth=1.7;c.lineCap="round";c.lineJoin="round"
                            c.beginPath();c.moveTo(5,11);c.lineTo(12.5,3);c.lineTo(20,11);c.moveTo(12.5,4);c.lineTo(12.5,19)
                            c.moveTo(3,15);c.lineTo(3,20);c.quadraticCurveTo(3,23,6,23);c.lineTo(19,23);c.quadraticCurveTo(22,23,22,20);c.lineTo(22,15);c.stroke()
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth:true;spacing:4
                    Label{
                        Layout.fillWidth:true;text:drop.containsDrag?(root.quick?"松手，直接选择转换格式":"松手添加文件"):root.fileCount?"已选择 "+root.fileCount+" 个文件":root.quick?"拖入文件即转换":"添加需要转换的文件"
                        font.pixelSize:16;font.weight:Font.DemiBold;color:Theme.ink;elide:Text.ElideRight
                    }
                    SmallLabel{objectName:"conversionHotkeyHint";Layout.fillWidth:true;elide:Text.ElideRight;text:root.fileCount?(root.converter.selectedProfile||"本地文件")+" · "+root.converter.choices.length+" 项共同支持":root.quick?"资源管理器按住 "+converter.settings.modifier+" 拖动 · "+converter.settings.hotkey:"支持 "+root.totalFormats+" 项操作 · 本地离线 · "+converter.settings.hotkey}
                }
                GlassButton{objectName:"formatChoose";text:root.quick?"选择文件":"添加文件";accent:root.quick;onClicked:chooser.open()}
                GlassButton{objectName:"formatChooseFolder";text:root.width>630?"文件夹":"目录";quiet:true;onClicked:folderChooser.open()}
                GlassButton{objectName:"formatClipboard";text:"剪贴板";glyph:root.width>580?"clip":"";onClicked:{if(root.quick){if(!converter.quickClipboard()&&converter.files.length)root.setCategory("all")}else converter.fromClipboard()}}
            }
            DropArea {
                id:drop;objectName:"conversionDropZone";anchors.fill:parent
                onEntered:e=>{if(e.hasUrls)e.accept(Qt.CopyAction);else e.accepted=false}
                onDropped:e=>{if(e.hasUrls){const paths=Array.from(e.urls).map(x=>String(x));e.accept(Qt.CopyAction);Qt.callLater(()=>root.acceptFiles(paths,true))}}
            }
        }
        SheetSurface {
            visible:root.fileCount>0;radius:15
            Layout.fillWidth:true;Layout.preferredHeight:Math.min(82,Math.ceil(root.fileCount/2)*30+14)
            RowLayout {
                anchors.fill:parent;anchors.margins:7;spacing:7
                ListView {
                    id:files
                    Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                    model:converter.files;spacing:2
                    ScrollBar.vertical:ScrollBar{}
                    delegate:RowLayout {
                        required property int index
                        required property var modelData
                        width:files.width-7;height:27;spacing:6
                        Rectangle{
                            Layout.preferredWidth:48;Layout.preferredHeight:23;radius:7;color:Theme.button
                            Label{anchors.centerIn:parent;text:modelData.type.toUpperCase();font.pixelSize:10;color:Theme.accent}
                        }
                        Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideMiddle;color:Theme.ink;font.pixelSize:12}
                        SmallLabel{visible:modelData.clipboard;text:"剪贴板"}
                        GlassButton{text:"×";quiet:true;implicitWidth:26;implicitHeight:26;onClicked:converter.remove(index);Accessible.name:"移除 "+modelData.name}
                    }
                }
                GlassButton{objectName:"formatQuickRing";text:root.quick?"选择格式":"环形选择";glyph:"convert";accent:root.quick;onClicked:if(!converter.showSelectionRing())root.setCategory("all")}
                GlassButton{text:"清空";objectName:"formatClear";quiet:true;onClicked:converter.clear()}
            }
        }
        Flow {
            id:tabs;Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:3
            CategoryChip{key:"quick";text:"快速转换"}
            CategoryChip{key:"all";text:"全部操作 "+root.totalFormats}
            CategoryChip{key:"compatible";text:"适配当前文件";visible:root.fileCount>0}
            Repeater{
                model:root.advanced?converter.catalog:[]
                delegate:CategoryChip{
                    required property var modelData
                    key:modelData.id;text:modelData.group
                }
            }
            CategoryChip{key:"history";text:"记录 "+(converter.active.length?"("+converter.active.length+")":"")}
        }
        ScrollView {
            id:scroll;objectName:"formatScroll"
            Layout.fillWidth:true;Layout.fillHeight:true
            contentWidth:availableWidth;clip:true
            ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
            ColumnLayout {
                width:Math.max(0,scroll.availableWidth-6);spacing:9
                SheetSurface{
                    visible:root.quick&&!root.fileCount;Layout.fillWidth:true;implicitHeight:74;radius:15
                    RowLayout{
                        anchors.fill:parent;anchors.margins:12;spacing:9
                        ColumnLayout{
                            Layout.fillWidth:true;spacing:4
                            Label{Layout.fillWidth:true;text:"拖入 → 选择格式 → 完成";color:Theme.ink;font.pixelSize:15;font.bold:true}
                            SmallLabel{Layout.fillWidth:true;wrapMode:Text.Wrap;text:"默认保存到源文件旁，不覆盖原文件。更多格式、参数与批量操作可在全部格式中设置。"}
                        }
                        GlassButton{text:"全部格式";objectName:"formatBrowseAll";quiet:true;onClicked:root.setCategory("all")}
                    }
                }
                RowLayout {
                    visible:root.advanced;Layout.fillWidth:true
                    Label{
                        text:root.category==="all"?"格式能力目录":root.category==="compatible"?"自动匹配 · "+root.converter.selectedProfile:"目标格式";color:Theme.ink;font.pixelSize:14;font.bold:true
                    }
                    Item{Layout.fillWidth:true}
                    SmallLabel{text:root.fileCount?"高亮目标可使用 · 灰色暂不兼容":"先选择格式或添加文件"}
                }
                SheetSurface{
                    visible:root.advanced&&(!converter.engineStatus.office||!converter.engineStatus.rhwp)
                    Layout.fillWidth:true;implicitHeight:54;radius:12
                    RowLayout{
                        anchors.fill:parent;anchors.margins:9
                        SmallLabel{Layout.fillWidth:true;wrapMode:Text.Wrap;text:(!converter.engineStatus.office?"办公版式互转需本机 LibreOffice。 ":"")+(!converter.engineStatus.rhwp?"HWP/HWPX 版式互转需本机 rhwp。":"")}
                        GlassButton{text:"转换设置";quiet:true;onClicked:parameters.open()}
                    }
                }
                GridLayout {
                    visible:root.advanced
                    Layout.fillWidth:true;columns:(root.category==="all"||root.category==="compatible")&&root.width>=565?2:1;columnSpacing:9;rowSpacing:9
                    Repeater {
                        model:root.advanced?root.filtered:[]
                        delegate:FormatCard{required property var modelData;groupData:modelData;Layout.preferredWidth:1}
                    }
                }
                FrostPane {
                    visible:root.advanced&&root.category!=="all"&&!!root.selectedAction&&root.filtered.some(g=>g.group===root.selectedGroup)
                    Layout.fillWidth:true;implicitHeight:quickParams.implicitHeight+24;radius:18
                    ColumnLayout {
                        id:quickParams;anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top;anchors.margins:12;spacing:8
                        RowLayout {
                            Layout.fillWidth:true
                            SectionTitle{text:root.selectedLabel+" · 快速参数"}
                            GlassButton{text:"全部参数";quiet:true;onClicked:parameters.open()}
                        }
                        SmallLabel{Layout.fillWidth:true;text:root.selectedHint+" · "+(root.fileCount?(root.selectedReady?"所选文件均支持":"所选文件不兼容"):"添加文件后即可转换");wrapMode:Text.Wrap}
                        Flow {
                            visible:root.selectedGroup==="图片";Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:6
                            Repeater {
                                model:[{name:"原画",value:95},{name:"高清",value:90},{name:"均衡",value:80},{name:"小体积",value:60}]
                                delegate:GlassButton{
                                    required property var modelData
                                    text:modelData.name+" "+modelData.value+"%";accent:converter.settings.quality===modelData.value
                                    onClicked:converter.configure({quality:modelData.value})
                                }
                            }
                        }
                        SmallLabel {
                            Layout.fillWidth:true;wrapMode:Text.Wrap
                            text:root.selectedGroup==="图片"?"最大边长："+(converter.settings.max_size||"原尺寸")+" · "+(converter.settings.gray?"灰度":"原色")+" · "+(converter.settings.strip?"去元数据":"保留元数据"):
                                root.selectedGroup==="PDF"?"DPI "+converter.settings.dpi+" · 页码："+(converter.settings.pages||"全部"):
                                root.selectedGroup==="数据"?"工作表："+(converter.settings.sheet||"全部"):
                                root.selectedGroup==="音频"?"码率 "+converter.settings.audio_bitrate+" kbps":
                                root.selectedGroup==="视频"?"视频码率 "+converter.settings.video_bitrate+" kbps · 最大边长 "+(converter.settings.max_size||"原尺寸"):
                                root.selectedGroup==="字幕"?"本地保留时间轴与文字":"保留源文件，仅生成新的输出"
                        }
                        RowLayout {
                            Layout.fillWidth:true
                            SmallLabel{Layout.fillWidth:true;elide:Text.ElideMiddle;text:"保存位置："+(converter.settings.directory||"源文件旁")}
                            GlassButton{text:"更改";quiet:true;onClicked:outDir.open()}
                        }
                    }
                }
                SheetSurface {
                    visible:root.category==="all";Layout.fillWidth:true;implicitHeight:more.implicitHeight+24;radius:17
                    ColumnLayout{
                        id:more;anchors.top:parent.top;anchors.left:parent.left;anchors.right:parent.right;anchors.margins:12;spacing:6
                        SectionTitle{text:"更多格式 · 尚未接入"}
                        SmallLabel{Layout.fillWidth:true;wrapMode:Text.Wrap;text:"Office（DOCX / PPTX / HWP）、电子书、字体、OCR 与 CAD / 3D 等暂不可转换；不显示为可用格式，也不会自动下载引擎。"}
                    }
                }
                ColumnLayout {
                    visible:root.quick||root.category==="history"||root.category==="all";Layout.fillWidth:true;spacing:8
                    RowLayout{
                        Layout.fillWidth:true;visible:converter.active.length>0
                        SectionTitle{text:"转换中"}
                        Item{Layout.fillWidth:true}
                        SmallLabel{text:converter.active.length+" 个任务"}
                    }
                    Repeater {
                        model:converter.active
                        delegate:FrostPane{
                            required property var modelData
                            Layout.fillWidth:true;implicitHeight:59;radius:15
                            RowLayout{
                                anchors.fill:parent;anchors.margins:10;spacing:8
                                ColumnLayout{
                                    Layout.fillWidth:true;spacing:5
                                    Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideRight;color:Theme.ink;font.pixelSize:13}
                                    Rectangle{
                                        Layout.fillWidth:true;implicitHeight:5;radius:3;color:Theme.button
                                        Rectangle{height:parent.height;width:parent.width*Math.max(0,Math.min(1,modelData.percent/100));radius:3;color:Theme.accent;Behavior on width{enabled:Theme.motion;NumberAnimation{duration:Theme.numberTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}}}
                                    }
                                }
                                RollingNumber{value:modelData.percent;pixelSize:12;ink:Theme.secondary}
                                GlassButton{text:"取消";quiet:true;onClicked:converter.cancel(modelData.id)}
                            }
                        }
                    }
                                        RowLayout{
                        Layout.fillWidth:true
                        SectionTitle{text:"最近转换"}
                        Item{Layout.fillWidth:true}
                        GlassButton{visible:root.quick&&converter.results.length>4;text:"全部记录";quiet:true;onClicked:root.setCategory("history")}
                    }
                    SmallLabel{visible:!converter.results.length;text:"转换完成后，直接在这里打开结果或所在文件夹。"}
                    Repeater{
                        model:root.category==="history"?converter.results:converter.results.slice(0,4)
                        delegate:FrostPane{
                            required property var modelData
                            Layout.fillWidth:true;implicitHeight:modelData.ok?95:53;radius:15
                            ColumnLayout{
                                anchors.fill:parent;anchors.margins:9;spacing:4
                                RowLayout{
                                    Layout.fillWidth:true
                                    Label{text:modelData.ok?"✓":"!";font.bold:true;color:modelData.ok?Theme.success:Theme.warning}
                                    Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideMiddle;color:Theme.ink;font.pixelSize:13}
                                    SmallLabel{text:modelData.message;Layout.maximumWidth:Math.max(120,root.width*.42);elide:Text.ElideRight}
                                }
                                SmallLabel{visible:modelData.ok;Layout.fillWidth:true;text:modelData.path;elide:Text.ElideMiddle}
                                RowLayout{
                                    visible:modelData.ok;Layout.fillWidth:true
                                    GlassButton{text:"打开文件";accent:true;onClicked:converter.openFile(modelData.path)}
                                    GlassButton{text:"打开目录";onClicked:converter.openFolder(modelData.path)}
                                    GlassButton{text:"复制路径";quiet:true;onClicked:if(converter.copyPath(modelData.path))confirm()}
                                }
                            }
                        }
                    }
                }
            }
        }
        FrostPane {
            id:actionBar
            visible:root.advanced;radius:19;Layout.fillWidth:true;Layout.preferredHeight:77
            RowLayout {
                anchors.fill:parent;anchors.margins:11;spacing:9
                ColumnLayout{
                    Layout.fillWidth:true;spacing:3
                    Label{
                        Layout.fillWidth:true;text:!root.fileCount?"第一步 · 添加文件":!root.selectedReady?"第二步 · 选择兼容格式":"第三步 · "+root.selectedLabel
                        color:Theme.ink;font.pixelSize:14;font.weight:Font.DemiBold;elide:Text.ElideRight
                    }
                    SmallLabel{
                        Layout.fillWidth:true;elide:Text.ElideRight
                        text:root.selectedAction?(root.fileCount?(root.selectedReady?root.selectedHint+" · "+root.fileCount+" 个文件":"当前文件不兼容，请重新选择"):"请先添加文件 · "+root.selectedHint):(converter.status||"保留原文件 · 无需联网")
                        color:root.selectedAction&&root.fileCount&&!root.selectedReady?Theme.warning:Theme.secondary
                    }
                }
                GlassButton{objectName:"formatSettings";text:"转换参数";glyph:root.width>580?"settings":"";onClicked:parameters.open()}
                GlassButton{
                    objectName:"formatStart";text:root.fileCount?"开始转换":"选择文件";accent:true;enabled:root.fileCount===0||root.selectedReady
                    onClicked:{
                        if(!root.fileCount)chooser.open()
                        else if(converter.convert(root.selectedAction,"默认"))root.setCategory("history")
                    }
                }
            }
        }
    }
    Popup {
        id:parameters;objectName:"formatParameters";parent:root
        width:Math.min(470,root.width-14);height:Math.min(480,root.height-10);x:(root.width-width)/2;y:(root.height-height)/2
        modal:true;focus:true;padding:13;closePolicy:Popup.CloseOnEscape|Popup.CloseOnPressOutside
        background:SheetSurface{radius:22}
        contentItem:ColumnLayout {
            spacing:9
            RowLayout{
                Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:root.selectedLabel?root.selectedLabel+" · 转换参数":"转换参数";font.pixelSize:18;font.bold:true;color:Theme.ink}
                GlassButton{text:"完成";accent:true;onClicked:parameters.close()}
            }
            ScrollView{
                id:paramScroll;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
                ColumnLayout {
                    width:paramScroll.availableWidth-5;spacing:9
                    ColumnLayout{
                        Layout.fillWidth:true;visible:["图片","PDF",""].includes(root.selectedGroup)
                        SectionTitle{text:"图片与 PDF"}
                        RowLayout{
                            Layout.fillWidth:true
                            Label{Layout.fillWidth:true;text:"图片质量";color:Theme.ink}
                            GlassChoice{
                                model:["原画 95%","高清 90%","均衡 80%","小体积 60%","自定义"]
                                currentIndex:[95,90,80,60].includes(converter.settings.quality)?[95,90,80,60].indexOf(converter.settings.quality):4
                                onActivated:if(currentIndex<4)converter.configure({quality:[95,90,80,60][currentIndex]})
                            }
                        }
                        NumberField{Layout.fillWidth:true;title:"具体质量（1–100）";key:"quality";minimum:1;maximum:100}
                        NumberField{Layout.fillWidth:true;title:"最大边长（0 原始尺寸）";key:"max_size";minimum:0;maximum:16000}
                        ToggleRow{Layout.fillWidth:true;title:"转为灰度";key:"gray"}
                        ToggleRow{Layout.fillWidth:true;title:"去除图片元数据";key:"strip"}
                        NumberField{Layout.fillWidth:true;title:"PDF DPI（72–600）";key:"dpi";minimum:72;maximum:600}
                        StringField{Layout.fillWidth:true;title:"PDF 页码范围";key:"pages";hint:"全部；例如 1-3,5"}
                    }
                    ColumnLayout{
                        Layout.fillWidth:true;visible:["音频","视频",""].includes(root.selectedGroup)
                        SectionTitle{text:"音视频"}
                        NumberField{Layout.fillWidth:true;title:"音频码率 kbps";key:"audio_bitrate";minimum:32;maximum:512}
                        NumberField{Layout.fillWidth:true;title:"视频码率 kbps";key:"video_bitrate";minimum:200;maximum:50000}
                        NumberField{Layout.fillWidth:true;title:"视频最大边长（0 原始）";key:"max_size";minimum:0;maximum:7680}
                        NumberField{Layout.fillWidth:true;title:"GIF 帧率";key:"gif_fps";minimum:6;maximum:30}
                        NumberField{Layout.fillWidth:true;title:"GIF 最大宽度";key:"gif_width";minimum:160;maximum:1920}
                        ToggleRow{Layout.fillWidth:true;title:"优先硬件编码";key:"hardware"}
                    }
                    ColumnLayout{
                        Layout.fillWidth:true;visible:root.selectedGroup==="数据"||!root.selectedGroup
                        SectionTitle{text:"表格"}
                        StringField{Layout.fillWidth:true;title:"工作表名称";key:"sheet";hint:"留空保留全部工作表"}
                    }
                    SectionTitle{text:"本机办公引擎"}
                    RowLayout{
                        Layout.fillWidth:true
                        SmallLabel{Layout.fillWidth:true;text:converter.engineStatus.office?"LibreOffice 已检测到":"LibreOffice 未检测到";wrapMode:Text.Wrap}
                        GlassButton{text:"选择";onClicked:officeSelect.open()}
                        GlassButton{text:"官网";quiet:true;onClicked:Qt.openUrlExternally("https://www.libreoffice.org/download/download-libreoffice/")}
                    }
                    RowLayout{
                        Layout.fillWidth:true
                        SmallLabel{Layout.fillWidth:true;text:converter.engineStatus.rhwp?"rhwp 已检测到":"rhwp 未检测到";wrapMode:Text.Wrap}
                        GlassButton{text:"选择";onClicked:hwpSelect.open()}
                        GlassButton{text:"官方发布";quiet:true;onClicked:Qt.openUrlExternally("https://github.com/edwardkim/rhwp/releases/tag/v0.9.3")}
                    }
                    GlassButton{text:"重新检测";quiet:true;onClicked:converter.refreshEngines()}
                    SectionTitle{text:"输出与批处理"}
                    SmallLabel{Layout.fillWidth:true;text:converter.settings.directory||"生成在源文件旁边（剪贴板图片保存到转换结果文件夹）";wrapMode:Text.Wrap}
                    RowLayout{
                        GlassButton{text:"更改目录";onClicked:outDir.open()}
                        GlassButton{text:"恢复源文件旁";quiet:true;onClicked:converter.configure({directory:""})}
                        Item{Layout.fillWidth:true}
                    }
                    RowLayout{
                        Label{Layout.fillWidth:true;text:"同名处理";color:Theme.ink}
                        GlassChoice{model:["自动编号","询问后编号"];currentIndex:converter.settings.collision==="ask"?1:0;onActivated:converter.configure({collision:currentIndex?"ask":"rename"})}
                    }
                    NumberField{Layout.fillWidth:true;title:"并发任务数";key:"parallel";minimum:1;maximum:4}
                    StringField{Layout.fillWidth:true;title:"命名模板";key:"template";hint:"{name}"}
                    RowLayout{
                        Label{Layout.fillWidth:true;text:"剪贴板结果";color:Theme.ink}
                        GlassChoice{model:["文件路径","图片","不写回"];currentIndex:["path","image","none"].indexOf(converter.settings.clipboard_output);onActivated:converter.configure({clipboard_output:["path","image","none"][currentIndex]})}
                    }
                    ColumnLayout{
                        visible:!!root.selectedGroup;Layout.fillWidth:true
                        SectionTitle{text:"当前类别预设"}
                        SmallLabel{visible:!root.savedPresets.length;text:"尚无预设，可保存当前参数。"}
                        Repeater{
                            model:root.savedPresets
                            delegate:RowLayout{
                                required property var modelData;Layout.fillWidth:true
                                Label{Layout.fillWidth:true;text:modelData.name;elide:Text.ElideRight;color:Theme.ink}
                                GlassButton{text:"使用";onClicked:converter.applyPreset(modelData.id)}
                                GlassButton{text:"删除";quiet:true;onClicked:converter.deletePreset(modelData.id)}
                            }
                        }
                        RowLayout{
                            Layout.fillWidth:true
                            GlassField{id:presetName;Layout.fillWidth:true;placeholderText:"新预设名称"}
                            GlassButton{text:"保存";enabled:!!presetName.text.trim();onClicked:if(converter.savePreset(presetName.text,root.selectedGroup))presetName.text=""}
                        }
                    }
                }
            }
        }
    }
}
