import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout{
    id:root;objectName:"conversionSettingsPage";property var c:backend.conversion;spacing:9
    FolderDialog{id:outDir;title:"选择本机转换结果目录";onAccepted:c.setDirectoryUrl(String(selectedFolder))}
    FileDialog{id:ff;title:"选择已安装且可信的 ffmpeg.exe";nameFilters:["FFmpeg (ffmpeg.exe)"];onAccepted:c.setFFmpegUrl(String(selectedFile))}
    component Field:RowLayout{
        required property string title;required property string key
        Label{Layout.preferredWidth:110;text:parent.title;color:Theme.ink;font.pixelSize:12}
        GlassField{Layout.fillWidth:true;text:String(root.c.settings[parent.key]);onEditingFinished:{
            let v={};v[parent.key]=text;root.c.configure(v)
        }}
    }
    component Num:RowLayout{
        required property string title;required property string key;required property int lo;required property int hi
        Label{Layout.fillWidth:true;text:parent.title;color:Theme.ink;font.pixelSize:12}
        SpinBox{from:parent.lo;to:parent.hi;value:Number(root.c.settings[parent.key]);editable:true;onValueModified:{let v={};v[parent.key]=value;root.c.configure(v)}}
    }
    RowLayout{Layout.fillWidth:true
        Label{text:"Ctrl 拖入环形菜单";color:Theme.ink;Layout.fillWidth:true}
        GlassSwitch{checked:c.settings.enabled;onToggled:c.configure({enabled:checked})}
    }
    RowLayout{Layout.fillWidth:true
        Label{text:"触发修饰键";color:Theme.ink;Layout.fillWidth:true}
        GlassChoice{model:["Ctrl","Alt","Shift","Ctrl+Shift","Ctrl+Alt","Alt+Shift"];currentIndex:model.indexOf(c.settings.modifier);onActivated:c.configure({modifier:currentText})}
    }
    Label{Layout.fillWidth:true;text:"普通 Ctrl 拖拽仍复制文件；暂停后拖入转换入口才显示环形菜单。可在下方设置全局快捷键。";wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:11}
    Field{Layout.fillWidth:true;title:"转换快捷键";key:"hotkey"}
    RowLayout{Layout.fillWidth:true
        Label{Layout.fillWidth:true;text:c.settings.directory||"默认生成在源文件旁边";wrapMode:Text.Wrap;color:Theme.ink}
        GlassButton{text:"选择目录";onClicked:outDir.open()}
        GlassButton{text:"源文件旁";quiet:true;onClicked:c.configure({directory:""})}
    }
    RowLayout{Layout.fillWidth:true
        Label{text:"同名处理";color:Theme.ink;Layout.fillWidth:true}
        GlassChoice{model:["自动编号","询问后编号"];currentIndex:c.settings.collision==="ask"?1:0;onActivated:c.configure({collision:currentIndex?"ask":"rename"})}
    }
    Field{Layout.fillWidth:true;title:"命名模板";key:"template"}
    Label{Layout.fillWidth:true;text:"可用变量 {name} 原名称 / {format} 目标格式 / {date} 日期；不会覆盖源文件。";color:Theme.secondary;wrapMode:Text.Wrap;font.pixelSize:11}
    Num{Layout.fillWidth:true;title:"并发任务（1–4）";key:"parallel";lo:1;hi:4}
    RowLayout{Layout.fillWidth:true;Label{text:"启用资源管理器右键菜单";color:Theme.ink;Layout.fillWidth:true}
        GlassSwitch{checked:c.settings.context_menu;onToggled:{if(!c.configure({context_menu:checked}))checked=c.settings.context_menu}}
    }
    RowLayout{Layout.fillWidth:true;Label{text:"剪贴板结果写回";color:Theme.ink;Layout.fillWidth:true}
        GlassChoice{model:["文件路径","图片（可用时）","不写回"];currentIndex:["path","image","none"].indexOf(c.settings.clipboard_output);onActivated:c.configure({clipboard_output:["path","image","none"][currentIndex]})}
    }
    Label{text:"图片质量与页面";font.bold:true;color:Theme.ink}
    Num{Layout.fillWidth:true;title:"图片质量（%）";key:"quality";lo:1;hi:100}
    Num{Layout.fillWidth:true;title:"最大边长（0 原尺寸）";key:"max_size";lo:0;hi:7680}
    Num{Layout.fillWidth:true;title:"PDF DPI";key:"dpi";lo:72;hi:600}
    Field{Layout.fillWidth:true;title:"PDF 页码范围";key:"pages"}
    Field{Layout.fillWidth:true;title:"表格工作表名";key:"sheet"}
    RowLayout{Layout.fillWidth:true
        Label{text:"灰度转换";color:Theme.ink;Layout.fillWidth:true} GlassSwitch{checked:c.settings.gray;onToggled:c.configure({gray:checked})}
        Label{text:"移除图片元数据";color:Theme.ink} GlassSwitch{checked:c.settings.strip;onToggled:c.configure({strip:checked})}
    }
    Label{text:"音视频";font.bold:true;color:Theme.ink}
    Num{Layout.fillWidth:true;title:"音频 kbps";key:"audio_bitrate";lo:32;hi:512}
    Num{Layout.fillWidth:true;title:"视频 kbps";key:"video_bitrate";lo:200;hi:50000}
    Num{Layout.fillWidth:true;title:"GIF 帧率";key:"gif_fps";lo:6;hi:30}
    Num{Layout.fillWidth:true;title:"GIF 最大宽度";key:"gif_width";lo:160;hi:1920}
    RowLayout{Layout.fillWidth:true;Label{text:"硬件编码优先";color:Theme.ink;Layout.fillWidth:true}
        GlassSwitch{checked:c.settings.hardware;onToggled:c.configure({hardware:checked})}
    }
    RowLayout{Layout.fillWidth:true;Label{Layout.fillWidth:true;text:c.settings.ffmpeg_path||(c.settings.prefer_system?"自动检查本机 PATH / 内置离线引擎":"使用已校验的内置引擎");color:Theme.secondary;wrapMode:Text.Wrap}
        GlassButton{text:"选择 FFmpeg";onClicked:ff.open()}
        GlassButton{text:"自动";onClicked:c.configure({ffmpeg_path:""})}
    }
    RowLayout{Layout.fillWidth:true;Label{text:"优先复用系统已安装 FFmpeg";color:Theme.ink;Layout.fillWidth:true}
        GlassSwitch{checked:c.settings.prefer_system;onToggled:c.configure({prefer_system:checked})}}
    Label{text:"预设管理";font.bold:true;color:Theme.ink}
    RowLayout{Layout.fillWidth:true
        GlassField{id:presetName;Layout.fillWidth:true;placeholderText:"例如 高清分享"}
        GlassChoice{id:presetGroup;model:c.groups;currentIndex:0}
        GlassButton{text:"保存当前预设";onClicked:if(c.savePreset(presetName.text,presetGroup.currentText))presetName.text=""}
    }
    Repeater{
        model:c.settings.presets
        delegate:RowLayout{
            required property var modelData;Layout.fillWidth:true
            Label{Layout.fillWidth:true;text:modelData.group+" · "+modelData.name;elide:Text.ElideRight;color:Theme.ink}
            GlassButton{text:"应用";onClicked:c.applyPreset(modelData.id)}
            GlassButton{text:"删除";quiet:true;onClicked:c.deletePreset(modelData.id)}
        }
    }
    Label{text:"环形菜单 · 显示类别与优先顺序";font.bold:true;color:Theme.ink}
    Label{Layout.fillWidth:true;text:"这里的隐藏与排序只影响拖拽环形菜单；工作台始终列出全部已支持的格式。";wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:11}
    Flow{Layout.fillWidth:true;spacing:6
        Repeater{model:c.groups;delegate:GlassButton{required property string modelData;text:modelData;accent:!c.settings.hidden_groups.includes(modelData);onClicked:c.toggleGroup(modelData)}}
    }
    ListView{
        id:orders;Layout.fillWidth:true;Layout.preferredHeight:245;clip:true;model:c.formats;spacing:4;boundsBehavior:Flickable.StopAtBounds
        ScrollBar.vertical:ScrollBar{}
        delegate:Rectangle{
            id:row;required property var modelData;required property int index;width:orders.width-6;height:36;radius:8;color:Theme.card
            RowLayout{
                anchors.fill:parent;anchors.margins:4;spacing:5
                Label{text:"⠿";font.pixelSize:20;color:Theme.secondary;Layout.preferredWidth:25
                    MouseArea{anchors.fill:parent;cursorShape:Qt.SizeVerCursor
                        onReleased:e=>{
                            let point=mapToItem(orders.contentItem,e.x,e.y)
                            let i=orders.indexAt(8,point.y)
                            if(i>=0&&i!==row.index)c.moveFormat(row.modelData.action,i)
                        }}
                }
                Label{Layout.fillWidth:true;text:row.modelData.label+" · "+row.modelData.group;color:Theme.ink}
                GlassButton{text:row.modelData.pinned?"置顶✓":"置顶";quiet:true;onClicked:c.toggleFormat(row.modelData.action,"pinned")}
                GlassButton{text:row.modelData.hidden?"已隐藏":"显示";quiet:true;onClicked:c.toggleFormat(row.modelData.action,"hidden")}
            }
        }
    }
}
