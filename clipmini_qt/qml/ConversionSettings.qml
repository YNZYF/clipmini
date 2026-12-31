import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id:root;objectName:"conversionSettingsPage";property var c:backend.conversion;spacing:10
    readonly property bool canRelease:!ringOutDir.visible&&!outDir.visible&&!ff.visible&&!officeSelect.visible&&!hwpSelect.visible&&!layoutEditor.createMode&&!layoutEditor.draggingRing
    FolderDialog{id:ringOutDir;title:"选择环形转换专属目录";onAccepted:c.setRingDirectoryUrl(String(selectedFolder))}
    FolderDialog{id:outDir;title:"选择本机转换结果目录";onAccepted:c.setDirectoryUrl(String(selectedFolder))}
    FileDialog{id:ff;title:"选择已安装且可信的 ffmpeg.exe";nameFilters:["FFmpeg (ffmpeg.exe)"];onAccepted:c.setFFmpegUrl(String(selectedFile))}
    FileDialog{id:officeSelect;title:"选择已安装、可信的 LibreOffice 程序";nameFilters:["LibreOffice (soffice.exe soffice.com)"];onAccepted:c.setEngineUrl("office",String(selectedFile))}
    FileDialog{id:hwpSelect;title:"选择已安装、可信的 rhwp CLI";nameFilters:["rhwp (rhwp.exe)"];onAccepted:c.setEngineUrl("rhwp",String(selectedFile))}
    component Card:FrostPane{
        id:card
        required property string heading
        property string number:""
        default property alias items:body.data
        Layout.fillWidth:true;implicitHeight:body.implicitHeight+24;radius:17
        ColumnLayout{
            id:body;anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top;anchors.margins:12;spacing:9
            SectionTitle{text:card.heading;number:card.number}
        }
    }
    component Hint:Label{
        Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12
    }
    component Field:RowLayout{
        id:field
        required property string title;required property string key
        Layout.fillWidth:true;spacing:9
        Label{Layout.preferredWidth:132;Layout.minimumWidth:95;text:field.title;color:Theme.ink;font.pixelSize:13;wrapMode:Text.Wrap}
        GlassField{
            objectName:"conversionField-"+field.key;Accessible.name:field.title
            Layout.fillWidth:true;text:String(root.c.settings[field.key])
            onEditingFinished:{let v={};v[field.key]=text;if(!root.c.configure(v))text=String(root.c.settings[field.key])}
        }
    }
    component Num:RowLayout{
        id:num
        required property string title;required property string key;required property int lo;required property int hi
        Layout.fillWidth:true;spacing:9
        Label{Layout.fillWidth:true;text:num.title;color:Theme.ink;font.pixelSize:13;wrapMode:Text.Wrap}
        GlassField{
            Layout.preferredWidth:98;text:String(root.c.settings[num.key]);inputMethodHints:Qt.ImhDigitsOnly
            validator:IntValidator{bottom:num.lo;top:num.hi}
            onEditingFinished:{
                if(acceptableInput){let v={};v[num.key]=Number(text);if(!root.c.configure(v))text=String(root.c.settings[num.key])}
                else text=String(root.c.settings[num.key])
            }
        }
    }
    component Toggle:RowLayout{
        id:row
        required property string title;required property string key
        Layout.fillWidth:true
        Label{Layout.fillWidth:true;text:row.title;color:Theme.ink;font.pixelSize:13;wrapMode:Text.Wrap}
        GlassSwitch{
            checked:!!root.c.settings[row.key]
            onToggled:{let v={};v[row.key]=checked;if(!root.c.configure(v))checked=!!root.c.settings[row.key]}
        }
    }
    Card{
        heading:"拖拽与快捷键";number:"01"
        RowLayout{
            Layout.fillWidth:true
            Label{objectName:"conversionTriggerLabel";Layout.fillWidth:true;text:"拖拽打开环形菜单";font.pixelSize:14;font.weight:Font.DemiBold;color:Theme.ink;wrapMode:Text.Wrap}
            GlassSwitch{objectName:"conversionDragEnabled";checked:c.settings.enabled;onToggled:c.configure({enabled:checked})}
        }
        RowLayout{
            Layout.fillWidth:true
            Label{text:"触发修饰键";font.pixelSize:13;color:Theme.ink;Layout.fillWidth:true}
            GlassChoice{
                objectName:"conversionModifier";Accessible.name:"触发修饰键";Layout.preferredWidth:138
                model:["Ctrl","Alt","Shift","Ctrl+Shift","Ctrl+Alt","Alt+Shift"];currentIndex:model.indexOf(c.settings.modifier)
                onActivated:c.configure({modifier:currentText})
            }
        }
        Hint{
            objectName:"conversionTriggerHint";Accessible.name:"当前触发修饰键："+c.settings.modifier
            text:"按住 "+c.settings.modifier+" 拖动资源管理器或桌面的文件，环形菜单会自动出现在光标附近，不需要停留或经过额外入口。拖向亮起的格式并松手即可转换；继续向外移动可选预设。拖出圆环继续原来的 Windows 拖放，松开修饰键或 Esc 取消。"
        }
        Toggle{title:"先拖拽，再按 "+c.settings.modifier+" 也可触发";key:"late_modifier"}
        Num{title:"环形菜单尺寸（像素）";key:"ring_size";lo:380;hi:560}
        Toggle{title:c.settings.modifier.includes("Alt")?"Tab 键切换（点击环模式）":"Tab 键切换正面 / 背面";key:"flip_tab"}
        Toggle{title:c.settings.modifier.includes("Alt")?"滚轮切换正 / 背面（Alt 拖拽必需）":"鼠标滚轮切换正面 / 背面";key:"flip_wheel";enabled:!c.settings.modifier.includes("Alt")}
        Hint{visible:c.settings.modifier.includes("Alt");text:"Windows Alt+Tab 保留为系统窗口切换，带 Alt 拖拽时使用滚轮翻页，不拦截系统快捷键；点击环模式仍可使用 Tab。"}
        Field{title:"转换快捷键";key:"hotkey"}
        Toggle{title:"剪贴板有文件或图片时，快捷键直接打开环形选择";key:"clipboard_ring"}
        Hint{text:"剪贴板为空时仍打开完整格式工作台。环形菜单不占用资源管理器键盘焦点；拖动到有效扇区才请求复制操作，不移动或删除原文件。"}
    }
    Card{
        heading:"环形菜单布局";number:"02"
        Hint{text:"预览和实环使用相同扇区方向。拖动排序；点扇区后替换，点中心或＋添加可新增功能。每次真实拖入自动按扩展名匹配独立类别，不继承上次手选类别。适用格式根据实际引擎过滤；无匹配自定义项时使用兼容默认菜单。混合文件仅显示共同支持的目标。"}
        ConversionLayoutEditor{id:layoutEditor;Layout.fillWidth:true;converter:root.c}
        RowLayout{
            visible:c.settings.hidden.length>0||c.settings.hidden_groups.length>0;Layout.fillWidth:true
            Hint{Layout.fillWidth:true;text:"之前保存了全局隐藏的格式或类别。"}
            GlassButton{text:"恢复全部隐藏项";quiet:true;onClicked:c.configure({hidden:[],hidden_groups:[]})}
        }
    }
    Card{
        heading:"本机办公与韩文转换引擎";number:""
        Hint{text:"不自动下载或常驻运行大型引擎。安装或选择可信本机程序后，相关版式转换才会出现；转换使用独立临时进程，不使用原 Office 用户配置。"}
        RowLayout{
            Layout.fillWidth:true
            Hint{text:c.engineStatus.office?"LibreOffice · 已检测到":"LibreOffice · 未安装 / 未选择"}
            GlassButton{text:"选择程序";onClicked:officeSelect.open()}
            GlassButton{text:"官网";quiet:true;onClicked:Qt.openUrlExternally("https://www.libreoffice.org/download/download-libreoffice/")}
        }
        RowLayout{
            Layout.fillWidth:true
            Hint{text:c.engineStatus.rhwp?"rhwp · 已检测到":"rhwp · 未安装 / 未选择"}
            GlassButton{text:"选择程序";onClicked:hwpSelect.open()}
            GlassButton{text:"官方发布";quiet:true;onClicked:Qt.openUrlExternally("https://github.com/edwardkim/rhwp/releases/tag/v0.9.3")}
        }
        GlassButton{text:"重新检测本机引擎";quiet:true;onClicked:c.refreshEngines()}
    }
    Card{
        heading:"输出与批处理";number:"03"
        SectionTitle{text:"快速环形转换 · 独立保存位置"}
        Hint{text:c.settings.ring_directory?"环形转换保存到："+c.settings.ring_directory:"默认：分别保存到每个源文件旁边（与工作台目录无关）。"}
        RowLayout{
            Layout.fillWidth:true
            GlassButton{text:"环形专属目录";onClicked:ringOutDir.open()}
            GlassButton{text:"恢复默认源文件旁";quiet:true;onClicked:c.configure({ring_directory:""})}
            Item{Layout.fillWidth:true}
        }
        RowLayout{
            Layout.fillWidth:true
            Label{text:"环形同名处理";color:Theme.ink;Layout.fillWidth:true;font.pixelSize:13}
            GlassChoice{model:["自动编号","询问后编号"];currentIndex:c.settings.ring_collision==="ask"?1:0;onActivated:c.configure({ring_collision:currentIndex?"ask":"rename"})}
        }
        Field{title:"环形命名模板";key:"ring_template"}
        Hint{text:"默认文件名保持原名，仅改变格式；同名另存。多文件分别转换各自位置，合并或打包的单个文件在首个源文件旁；剪贴板临时图片放到本机转换结果文件夹。"}
        SectionTitle{text:"工作台与右键直接转换 · 独立目录"}
        Hint{text:c.settings.directory||"默认生成在源文件旁边，源文件不会被删除或覆盖。"}
        RowLayout{
            Layout.fillWidth:true
            GlassButton{text:"选择目录";onClicked:outDir.open()}
            GlassButton{text:"恢复源文件旁";quiet:true;onClicked:c.configure({directory:""})}
            Item{Layout.fillWidth:true}
        }
        RowLayout{
            Layout.fillWidth:true
            Label{text:"同名处理";color:Theme.ink;Layout.fillWidth:true;font.pixelSize:13}
            GlassChoice{model:["自动编号","询问后编号"];currentIndex:c.settings.collision==="ask"?1:0;onActivated:c.configure({collision:currentIndex?"ask":"rename"})}
        }
        Field{title:"命名模板";key:"template"}
        Hint{text:"可用变量：{name} 原名称、{format} 目标格式、{date} 日期。"}
        Num{title:"并发任务（1–4）";key:"parallel";lo:1;hi:4}
        RowLayout{
            Layout.fillWidth:true
            Label{text:"剪贴板结果写回";color:Theme.ink;Layout.fillWidth:true;font.pixelSize:13}
            GlassChoice{model:["文件路径","图片（可用时）","不写回"];currentIndex:["path","image","none"].indexOf(c.settings.clipboard_output);onActivated:c.configure({clipboard_output:["path","image","none"][currentIndex]})}
        }
        Toggle{title:"启用资源管理器右键菜单";key:"context_menu"}
    }
    Card{
        heading:"预设管理";number:"04"
        Hint{text:"先设置下方转换参数，再保存为命名预设。适用类别的已保存预设会出现在该格式扇区外侧，可直接选用而不改变默认设置。"}
        RowLayout{
            Layout.fillWidth:true
            GlassField{id:presetName;Layout.fillWidth:true;placeholderText:"例如 高清分享"}
            GlassChoice{id:presetGroup;model:c.groups;currentIndex:0}
            GlassButton{text:"保存";accent:true;enabled:!!presetName.text.trim();onClicked:if(c.savePreset(presetName.text,presetGroup.currentText))presetName.text=""}
        }
        Hint{visible:!c.settings.presets.length;text:"暂无自定义预设。"}
        Repeater{
            model:c.settings.presets
            delegate:RowLayout{
                required property var modelData;Layout.fillWidth:true
                Label{Layout.fillWidth:true;text:modelData.group+" · "+modelData.name;elide:Text.ElideRight;color:Theme.ink}
                GlassButton{text:"应用";onClicked:c.applyPreset(modelData.id)}
                GlassButton{text:"删除";quiet:true;onClicked:c.deletePreset(modelData.id)}
            }
        }
    }
    Card{
        heading:"图片、PDF 与文档";number:"05"
        Num{title:"图片质量（%）";key:"quality";lo:1;hi:100}
        Num{title:"最大边长（0 原尺寸）";key:"max_size";lo:0;hi:16000}
        Toggle{title:"灰度转换";key:"gray"}
        Toggle{title:"移除图片元数据";key:"strip"}
        Num{title:"PDF DPI";key:"dpi";lo:72;hi:600}
        Field{title:"PDF 页码范围";key:"pages"}
        Field{title:"表格工作表名";key:"sheet"}
    }
    Card{
        heading:"音视频与本机引擎";number:"06"
        Num{title:"音频 kbps";key:"audio_bitrate";lo:32;hi:512}
        Num{title:"视频 kbps";key:"video_bitrate";lo:200;hi:50000}
        Num{title:"GIF 帧率";key:"gif_fps";lo:6;hi:30}
        Num{title:"GIF 最大宽度";key:"gif_width";lo:160;hi:1920}
        Toggle{title:"优先硬件编码";key:"hardware"}
        Hint{text:c.settings.ffmpeg_path||(c.settings.prefer_system?"自动检查本机 PATH / 内置离线引擎":"使用已校验的内置离线引擎")}
        RowLayout{
            Layout.fillWidth:true;GlassButton{text:"选择 FFmpeg";onClicked:ff.open()}
            GlassButton{text:"自动选择";quiet:true;onClicked:c.configure({ffmpeg_path:""})}
        }
        Toggle{title:"优先复用系统已安装 FFmpeg";key:"prefer_system"}
        Hint{text:"转换按需在本机子进程执行；闲置时不加载文件转换引擎。未接入的 Office/HWP、电子书、字体与 OCR 不会自动联网下载。"}
    }
}
