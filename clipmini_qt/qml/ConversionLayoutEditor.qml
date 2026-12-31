import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item{
    id:editor
    objectName:"conversionLayoutEditor"
    required property var converter
    property string profileName:"图片"
    property string faceName:"front"
    property int selectedSlot:-1
    property string categorySearch:""
    property string functionSearch:""
    property string filterName:"all"
    property string createMode:""
    property var groupActions:[]
    readonly property bool draggingRing:visual.dragging
    readonly property bool wide:width>=630
    readonly property bool medium:width>=455
    implicitHeight:wide?620:medium?830:1140
    readonly property var model:converter.profileLayouts
    readonly property var layoutData:model.find(row=>row.group===profileName)||({front:[],back:[],catalog:[],available:[],source:"",customized:false})
    readonly property var slots:faceName==="front"?layoutData.front:layoutData.back
    readonly property int cap:faceName==="front"?6:8
    readonly property var chosen:selectedSlot>=0&&selectedSlot<slots.length?slots[selectedSlot]:null
    readonly property var profiles:model.filter(row=>!categorySearch||[row.group,row.display,row.source].join(" ").toLowerCase().includes(categorySearch.toLowerCase()))
    readonly property var functions:layoutData.catalog.filter(a=>{
        if(createMode==="group"&&!(a.kind==="format"||a.kind==="tool"))return false
        if(filterName!=="all"&&createMode!=="group"&&a.kind!==filterName)return false
        return !functionSearch||(a.label+" "+a.hint+" "+a.category).toLowerCase().includes(functionSearch.toLowerCase())
    })
    function assign(index,action){
        if(index<0)index=slots.length
        index=Math.min(index,slots.length)
        if(index>=cap)return
        if(converter.setProfileSlot(profileName,faceName,index,action))selectedSlot=index
    }
    function choose(action){
        if(createMode==="group"){
            let next=groupActions.slice(),idx=next.indexOf(action)
            if(idx>=0)next.splice(idx,1)
            else if(next.length<7)next.push(action)
            groupActions=next
        }else assign(selectedSlot,action)
    }
    Connections{target:converter;function onProfileMatched(profile){if(editor.model.some(r=>r.group===profile))editor.selectProfile(profile)}}
    function selectProfile(name){profileName=name;faceName="front";selectedSlot=-1;groupActions=[];createMode="";filterName="all"}
    function switchFace(name){faceName=name;selectedSlot=-1}
    onSlotsChanged:if(selectedSlot>slots.length)selectedSlot=slots.length

    GridLayout{
        anchors.fill:parent;columns:editor.wide?3:editor.medium?2:1;columnSpacing:9;rowSpacing:9
        SheetSurface{
            id:profilePane
            Layout.row:0;Layout.column:0;Layout.columnSpan:editor.wide?1:editor.medium?2:1
            Layout.preferredWidth:editor.wide?149:editor.width;Layout.fillWidth:!editor.wide
            Layout.preferredHeight:editor.wide?editor.height:165;Layout.fillHeight:editor.wide;radius:14
            ColumnLayout{
                anchors.fill:parent;anchors.margins:9;spacing:7
                Label{text:"1 · 选择类别";color:Theme.ink;font.bold:true;font.pixelSize:14}
                GlassField{Layout.fillWidth:true;placeholderText:"搜索类别/扩展名";text:editor.categorySearch;onTextEdited:editor.categorySearch=text;font.pixelSize:12}
                ListView{
                    id:profileList;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;model:editor.profiles;spacing:3
                    ScrollBar.vertical:ScrollBar{}
                    delegate:GlassButton{
                        id:profileButton;required property var modelData
                        width:profileList.width-5;implicitHeight:modelData.display.length>9?43:34
                        objectName:"layoutProfile-"+modelData.group
                        Accessible.name:"配置 "+modelData.group
                        text:modelData.display
                        contentItem:RowLayout{
                            spacing:3
                            Label{Layout.fillWidth:true;text:profileButton.text;color:profileButton.labelInk;font.pixelSize:11;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight}
                            Rectangle{
                                Layout.preferredWidth:34;Layout.preferredHeight:20;radius:9;color:profileButton.accent?Qt.rgba(1,1,1,.16):Theme.button
                                Label{anchors.centerIn:parent;text:profileButton.modelData.front.length+"·"+profileButton.modelData.back.length;color:profileButton.labelInk;font.pixelSize:10}
                            }
                        }
                        accent:editor.profileName===modelData.group;quiet:!accent;padding:7
                        onClicked:editor.selectProfile(modelData.group)
                    }
                }
                Label{visible:editor.wide;text:"数字为正 · 背数量";font.pixelSize:10;color:Theme.secondary;Layout.fillWidth:true;wrapMode:Text.Wrap}
            }
        }
        SheetSurface{
            id:centerPane
            Layout.row:editor.wide?0:1;Layout.column:editor.wide?1:0
            Layout.fillWidth:true;Layout.preferredWidth:editor.wide?230:editor.medium?editor.width*.55:editor.width
            Layout.fillHeight:editor.wide||editor.medium;Layout.preferredHeight:editor.wide?editor.height:430;radius:14
            ColumnLayout{
                anchors.fill:parent;anchors.margins:10;spacing:7
                Label{text:"2 · 排列扇区";font.pixelSize:14;font.bold:true;color:Theme.ink}
                RowLayout{
                    Layout.fillWidth:true;spacing:5
                    GlassButton{objectName:"profileFront";Accessible.name:"编辑正面";Layout.fillWidth:true;text:"正面 "+editor.layoutData.front.length+"/6";accent:editor.faceName==="front";onClicked:editor.switchFace("front")}
                    GlassButton{objectName:"profileBack";Accessible.name:"编辑背面";Layout.fillWidth:true;text:"背面 "+editor.layoutData.back.length+"/8";accent:editor.faceName==="back";onClicked:editor.switchFace("back")}
                }
                RingLayoutPreview{
                    id:visual;Layout.fillWidth:true;Layout.preferredHeight:Math.min(300,Math.max(205,editor.wide?editor.width-365:editor.medium?editor.width*.48:editor.width-30))
                    slots:editor.slots;capacity:editor.cap;caption:editor.layoutData.display||editor.profileName;selected:editor.selectedSlot
                    onSelectSlot:index=>editor.selectedSlot=index
                    onReceiveFunction:(index,action)=>editor.assign(index,action)
                    onMoveSlot:(fromIndex,toIndex)=>{
                        if(converter.moveProfileSlot(editor.profileName,editor.faceName,fromIndex,toIndex))editor.selectedSlot=toIndex
                    }
                }
                Label{
                    Layout.fillWidth:true;text:editor.chosen?"替换 / 排序："+editor.chosen.label:editor.slots.length<editor.cap?"从右侧点选，或拖入中心添加":"本面已满，点击扇区替换"
                    color:Theme.accent;font.pixelSize:12;wrapMode:Text.Wrap
                }
                Flow{
                    Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:4
                    GlassButton{objectName:"profileAddSlot";text:"＋ 添加";accent:editor.selectedSlot===editor.slots.length;enabled:editor.slots.length<editor.cap;onClicked:editor.selectedSlot=editor.slots.length}
                    GlassButton{objectName:"profileUp";text:"向前";quiet:true;enabled:!!editor.chosen&&editor.selectedSlot>0;onClicked:if(converter.moveProfileSlot(editor.profileName,editor.faceName,editor.selectedSlot,editor.selectedSlot-1))editor.selectedSlot--}
                    GlassButton{objectName:"profileDown";text:"向后";quiet:true;enabled:!!editor.chosen&&editor.selectedSlot<editor.slots.length-1;onClicked:if(converter.moveProfileSlot(editor.profileName,editor.faceName,editor.selectedSlot,editor.selectedSlot+1))editor.selectedSlot++}
                    GlassButton{objectName:"profilePin";text:"置顶";quiet:true;enabled:!!editor.chosen&&editor.selectedSlot>0;onClicked:if(converter.moveProfileSlot(editor.profileName,editor.faceName,editor.selectedSlot,0))editor.selectedSlot=0}
                    GlassButton{objectName:"profileRemove";text:"移除";quiet:true;destructive:true;enabled:!!editor.chosen;onClicked:converter.removeProfileSlot(editor.profileName,editor.faceName,editor.selectedSlot)}
                }
                Rectangle{Layout.fillWidth:true;height:1;color:Theme.divider}
                Label{text:editor.layoutData.customized?"已保存自定义布局 · 按文件自动启用":"按扩展名自动匹配布局";font.pixelSize:12;font.bold:true;color:Theme.ink}
                Label{Layout.fillWidth:true;text:editor.layoutData.source;wrapMode:Text.Wrap;font.pixelSize:11;color:Theme.secondary;maximumLineCount:3;elide:Text.ElideRight}
                Label{Layout.fillWidth:true;visible:!!editor.layoutData.description;text:editor.layoutData.description||"";wrapMode:Text.Wrap;font.pixelSize:11;color:Theme.secondary}
                RowLayout{
                    Layout.fillWidth:true;visible:editor.layoutData.editableExtensions===true
                    GlassField{id:extensionBox;Layout.fillWidth:true;placeholderText:"额外扩展名，如 svg";text:editor.layoutData.overrideExtensions||"";font.pixelSize:11}
                    GlassButton{text:"应用";quiet:true;onClicked:converter.setProfileExtensions(editor.profileName,extensionBox.text)}
                }
                RowLayout{
                    Layout.fillWidth:true;visible:editor.profileName==="混合文件"
                    Label{Layout.fillWidth:true;wrapMode:Text.Wrap;text:"启用跨类别混合布局";color:Theme.ink;font.pixelSize:12}
                    GlassSwitch{checked:converter.settings.ring_mixed_enabled;onToggled:converter.configure({ring_mixed_enabled:checked})}
                }
                Label{
                    Layout.fillWidth:true;visible:!editor.chosen&&editor.slots.length===editor.cap
                    text:"当前面已满，选择已有扇区再替换。";font.pixelSize:11;color:Theme.secondary;wrapMode:Text.Wrap
                }
                Item{Layout.fillHeight:true}
                RowLayout{
                    Layout.fillWidth:true;spacing:6
                    GlassButton{objectName:"conversionRingPreview";Layout.fillWidth:true;text:"实环预览";glyph:"convert";accent:true;onClicked:converter.previewRing(editor.profileName,editor.faceName)}
                    GlassButton{text:"重置";quiet:true;enabled:editor.layoutData.customized;onClicked:{converter.resetProfile(editor.profileName);editor.selectedSlot=-1}}
                }
            }
        }
        SheetSurface{
            id:libraryPane
            Layout.row:editor.wide?0:editor.medium?1:2
            Layout.column:editor.wide?2:editor.medium?1:0
            Layout.preferredWidth:editor.wide?190:editor.medium?editor.width*.43:editor.width
            Layout.fillWidth:!editor.wide;Layout.fillHeight:editor.wide||editor.medium;Layout.preferredHeight:editor.wide?editor.height:editor.medium?430:440;radius:14
            ColumnLayout{
                anchors.fill:parent;anchors.margins:9;spacing:7
                Label{text:"3 · 可用功能";font.pixelSize:14;font.bold:true;color:Theme.ink}
                Flow{
                    Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:4
                    GlassButton{objectName:"layoutNewPreset";text:"＋ 预设";enabled:converter.groups.includes(editor.profileName);onClicked:{editor.createMode=editor.createMode==="preset"?"":"preset";editor.groupActions=[];nameInput.text=""}}
                    GlassButton{objectName:"layoutNewGroup";text:"＋ 分组";onClicked:{editor.createMode=editor.createMode==="group"?"":"group";editor.groupActions=[];nameInput.text=""}}
                }
                ColumnLayout{
                    visible:!!editor.createMode;Layout.fillWidth:true;spacing:4
                    GlassField{id:nameInput;objectName:"layoutCreationName";Layout.fillWidth:true;placeholderText:editor.createMode==="group"?"分组名称":"预设名称";font.pixelSize:12}
                    Label{Layout.fillWidth:true;wrapMode:Text.Wrap;text:editor.createMode==="group"?"点选 2–7 个实际功能："+editor.groupActions.length:"保存当前类别转换参数，生成可直接加入扇区的预设。";font.pixelSize:10;color:Theme.secondary}
                    RowLayout{
                        Layout.fillWidth:true
                        GlassButton{objectName:"layoutSaveCreation";text:"保存";accent:true;enabled:!!nameInput.text.trim()&&(editor.createMode!=="group"||editor.groupActions.length>=2)
                            onClicked:{
                                let ok=editor.createMode==="group"?converter.createRingGroup(editor.profileName,nameInput.text,editor.groupActions):converter.savePreset(nameInput.text,editor.profileName)
                                if(ok){editor.filterName=editor.createMode==="group"?"group":"preset";editor.createMode="";editor.groupActions=[];nameInput.text=""}
                            }}
                        GlassButton{text:"取消";quiet:true;onClicked:{editor.createMode="";editor.groupActions=[]}}
                    }
                }
                GlassField{Layout.fillWidth:true;placeholderText:"搜索功能/预设";text:editor.functionSearch;onTextEdited:editor.functionSearch=text;font.pixelSize:12}
                Flow{
                    Layout.fillWidth:true;Layout.preferredHeight:childrenRect.height;spacing:3
                    Repeater{
                        model:[{id:"all",name:"全部"},{id:"format",name:"格式"},{id:"tool",name:"工具"},{id:"preset",name:"预设"},{id:"group",name:"分组"}]
                        delegate:GlassButton{required property var modelData;objectName:"layoutFilter-"+modelData.id;text:modelData.name;accent:editor.filterName===modelData.id;quiet:!accent;padding:5;implicitHeight:27;onClicked:editor.filterName=modelData.id}
                    }
                }
                Label{Layout.fillWidth:true;wrapMode:Text.Wrap;text:editor.createMode==="group"?"选中功能加入自定义外圈。":editor.chosen?"点选功能替换 "+editor.chosen.label+"；拖动可精确选择位置。":"点选添加到本面；拖入扇区替换，拖入中心添加。";font.pixelSize:10;color:Theme.secondary}
                ListView{
                    id:available;objectName:"profileFunctionPalette";Layout.fillWidth:true;Layout.fillHeight:true;clip:true;model:editor.functions;spacing:4
                    ScrollBar.vertical:ScrollBar{}
                    delegate:Rectangle{
                        id:functionRow;required property var modelData
                        property string actionId:modelData.id
                        readonly property bool grouping:editor.createMode==="group"
                        readonly property bool allowed:modelData.engineReady!==false&&(grouping||!modelData.assigned)
                        readonly property bool picked:editor.groupActions.includes(actionId)
                        width:available.width-5;height:45;radius:10;color:picked?Theme.highlight:Theme.card;border.color:picked?Theme.ring:Theme.outline
                        objectName:"layoutAction-"+actionId
                        opacity:allowed?1:.62
                        RowLayout{
                            anchors.fill:parent;anchors.margins:6;spacing:4
                            ColumnLayout{
                                Layout.fillWidth:true;spacing:2
                                Label{Layout.fillWidth:true;text:modelData.label;elide:Text.ElideRight;color:Theme.ink;font.pixelSize:12;font.weight:Font.Medium}
                                Label{Layout.fillWidth:true;text:modelData.engineReady===false?"需要 "+modelData.engine:modelData.assigned&&!grouping?"已在布局中":modelData.hint;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:10}
                            }
                            Label{text:grouping?(picked?"✓":"＋"):modelData.assigned?"✓":"＋";color:Theme.accent;font.pixelSize:17}
                        }
                        Accessible.role:Accessible.Button
                        Accessible.name:"选择 "+modelData.label
                        Accessible.onPressAction:if(functionRow.allowed)editor.choose(functionRow.actionId)
                        MouseArea{
                            id:dragArea;anchors.fill:parent;enabled:functionRow.allowed;cursorShape:drag.active?Qt.ClosedHandCursor:Qt.PointingHandCursor
                            drag.target:functionRow.grouping?null:ghost;drag.threshold:8
                            onClicked:editor.choose(functionRow.actionId)
                            onReleased:{if(ghost.Drag.active)ghost.Drag.drop();ghost.x=0;ghost.y=0}
                            onCanceled:{ghost.x=0;ghost.y=0}
                        }
                        Rectangle{
                            id:ghost;z:20;width:functionRow.width;height:functionRow.height;radius:10
                            visible:dragArea.drag.active;opacity:.86;color:Theme.selected
                            Label{anchors.centerIn:parent;width:parent.width-8;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;text:functionRow.modelData.label;color:"white";font.pixelSize:12}
                            Drag.active:dragArea.drag.active
                            Drag.source:functionRow
                            Drag.keys:["qingyan-profile-action"]
                            Drag.hotSpot.x:width/2;Drag.hotSpot.y:height/2
                            Drag.supportedActions:Qt.CopyAction
                        }
                    }
                }
            }
        }
    }
}
