import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id:root;objectName:"conversionSettingsPage";property var c:backend.conversion;spacing:10
    FolderDialog{id:outDir;title:"选择本机转换结果目录";onAccepted:c.setDirectoryUrl(String(selectedFolder))}
    FileDialog{id:ff;title:"选择已安装且可信的 ffmpeg.exe";nameFilters:["FFmpeg (ffmpeg.exe)"];onAccepted:c.setFFmpegUrl(String(selectedFile))}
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
            Label{objectName:"conversionTriggerLabel";Layout.fillWidth:true;text:"按住 "+c.settings.modifier+" 拖拽打开环形菜单";font.pixelSize:14;font.weight:Font.DemiBold;color:Theme.ink;wrapMode:Text.Wrap}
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
            objectName:"conversionTriggerHint"
            text:"按住 "+c.settings.modifier+" 拖动资源管理器或桌面的文件，环形菜单会自动出现在光标附近，不需要停留或经过额外入口。拖向格式并松手即可转换；拖出圆环继续原来的 Windows 拖放，松开修饰键或 Esc 取消转换。"
        }
        Toggle{title:"先拖拽，再按 "+c.settings.modifier+" 也可触发";key:"late_modifier"}
        Num{title:"环形菜单尺寸（像素）";key:"ring_size";lo:380;hi:560}
        Toggle{title:"Tab 键切换正面 / 背面";key:"flip_tab"}
        Toggle{title:"鼠标滚轮切换正面 / 背面";key:"flip_wheel"}
        Field{title:"转换快捷键";key:"hotkey"}
        Toggle{title:"剪贴板有文件或图片时，快捷键直接打开环形选择";key:"clipboard_ring"}
        Hint{text:"剪贴板为空时仍打开完整格式工作台。环形菜单不占用资源管理器键盘焦点；拖动到有效扇区才请求复制操作，不移动或删除原文件。"}
    }
    Card{
        heading:"环形菜单布局";number:"02"
        Hint{text:"选取文件类型即可预览真实可点击圆环。正面显示前 6 个常用目标，背面展示其余能力；打包与更多选项可以在扇区外侧展开。隐藏和排序只影响环形菜单，工作台仍保留全部格式。"}
        RowLayout{
            Layout.fillWidth:true
            GlassChoice{id:profileGroup;objectName:"conversionProfile";Layout.fillWidth:true;model:c.groups;currentIndex:0}
            GlassButton{objectName:"conversionRingPreview";text:"预览环形菜单";glyph:"convert";accent:true;onClicked:c.previewRing(profileGroup.currentText)}
        }
        Flow{
            Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:6
            Repeater{model:c.groups;delegate:GlassButton{required property string modelData;text:modelData;accent:!c.settings.hidden_groups.includes(modelData);onClicked:c.toggleGroup(modelData)}}
        }
        RowLayout{
            Layout.fillWidth:true
            Label{Layout.fillWidth:true;text:profileGroup.currentText+" · 扇区顺序";font.pixelSize:13;color:Theme.ink}
            Label{text:"拖动排序 / 置顶 / 隐藏";font.pixelSize:11;color:Theme.secondary}
        }
        ListView{
            id:orders;Layout.fillWidth:true;Layout.preferredHeight:Math.min(245,model.length*40+5);clip:true
            model:c.formats.filter(r=>r.group===profileGroup.currentText);spacing:5;boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar{}
            delegate:SheetSurface{
                id:formatRow;required property var modelData;required property int index
                width:orders.width-6;height:36;radius:11
                RowLayout{
                    anchors.fill:parent;anchors.margins:4;spacing:5
                    Label{text:"⠿";font.pixelSize:20;color:Theme.secondary;Layout.preferredWidth:25
                        MouseArea{anchors.fill:parent;cursorShape:Qt.SizeVerCursor
                            onReleased:e=>{
                                let point=mapToItem(orders.contentItem,e.x,e.y)
                                let i=orders.indexAt(8,point.y)
                                if(i>=0&&i!==formatRow.index){
                                    let target=orders.model[i].action
                                    let globalIndex=c.formats.findIndex(row=>row.action===target)
                                    if(globalIndex>=0)c.moveFormat(modelData.action,globalIndex)
                                }
                            }}}
                    Label{Layout.fillWidth:true;text:modelData.label;color:Theme.ink;elide:Text.ElideRight}
                    GlassButton{text:modelData.pinned?"已置顶":"置顶";quiet:true;accent:modelData.pinned;onClicked:c.toggleFormat(modelData.action,"pinned")}
                    GlassButton{text:modelData.hidden?"已隐藏":"显示";quiet:true;onClicked:c.toggleFormat(modelData.action,"hidden")}
                }
            }
        }
    }
    Card{
        heading:"输出与批处理";number:"03"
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
