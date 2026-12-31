import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Dialogs

Popup {
    id: sheet
    objectName:detached?"deskAssistant":fromClips?"clipAssistant":compact?"floatAssistant":"mainAssistant"
    property bool compact:false
    property bool detached:false
    property var service:backend.assistant
    property bool probing:false
    property bool following:false
    property bool streaming:false
    property string previousAnswer:""
    function stopWriting(){
        service.cancel()
        waiting=false
        if(following)result.text=previousAnswer
        else if(streaming)preview=false
        streaming=false;following=false;error="已停止，未保存此次回复"
    }
    UsagePanel{id:usagePanel}
    ModelComparison{id:comparison}
    ChatHistory{
        id:history
        onResume:answer=>{
            sheet.error=""
            attach.checked=false;vision.clear()
            sheet.setup=false
            mode.currentIndex=9
            result.text=answer
            sheet.preview=true
        }
    }
    property string notice:""
    property bool setup:false
    onSetupChanged:service.editing(setup)
    property bool adding:false
    property bool visual:mode.currentIndex===10 || mode.currentIndex===11
    property var vision:service.vision
    readonly property var providers:[
        {name:"OpenAI",url:"https://api.openai.com/v1/chat/completions",model:"gpt-4o-mini"},
        {name:"DeepSeek",url:"https://api.deepseek.com/chat/completions",model:"deepseek-flash"},
        {name:"Grok",url:"https://api.grok.com/v1/chat/completions",model:"grok-4.7"},
        {name:"自定义",url:"",model:""}
    ]
    function preset(index){
        let provider=providers[index]
        secret.clear();error="";notice=""
        if(service.configured && provider.url!==service.endpoint)adding=true
        endpoint.text=provider.url
        modelName.text=provider.model
        remember.checked=service.canSave
        if(index===3)endpoint.forceActiveFocus()
        else secret.forceActiveFocus()
    }
    function configureApi(){
        let i=providers.findIndex(p=>p.url===service.endpoint)
        providerBox.currentIndex=i<0?3:i
        adding=false
        endpoint.text=service.endpoint
        modelName.text=service.model
        remember.checked=service.canSave && (!service.configured || service.saved)
        secret.clear()
        error=service.warning
        setup=true
    }
    property bool preview:false
    property bool reporting:mode.currentIndex!==0 && mode.currentIndex!==2
    readonly property var actions:["待办","日报","离线","周报","纪要","摘要","润色","西语","中文","自定义","识图","提取文字","对话"]
    readonly property string action:actions[mode.currentIndex]||"待办"
    property bool fromClips:false
    property alias selectedMode:mode.currentIndex
    function reuse(index){
        service.chat.reset()
        question.clear()
        request.clear()
        attach.checked=false
        vision.clear()
        source.text=result.text
        mode.currentIndex=index
        preview=false
        error=""
    }
    property string sourcePage
    property string sourceDay
    property string error:""
    property bool waiting:false
    parent:Overlay.overlay
    anchors.centerIn:detached?null:parent
    x:detached?5:0;y:detached?44:0
    modal:!detached
    closePolicy:Popup.CloseOnEscape
    width:detached?parent.width-10:Math.min(560,parent.width-18)
    height:detached?parent.height-52:Math.min(590,parent.height-18)
    padding:14
    background:SheetSurface{}
    function begin(selection,kind,clip){
        if(service.busy || service.panelOpen)return
        service.panelOpen=true
        service.chat.reset()
        if(clip!=="region")vision.clear()
        if(kind!==undefined)mode.currentIndex=kind
        else if(visual)mode.currentIndex=0
        if(visual && clip==="clipboard")vision.clipboard()
        else if(visual && clip && clip!=="region")vision.history(clip)
        if(service.busy)return
        notice=""
        setup=false
        attach.checked=false
        sourcePage=backend.pageId
        sourceDay=backend.day
        source.text=selection
        destination.currentIndex=Math.max(0,destination.model.findIndex(p=>p.id===sourcePage))
        preview=false
        error=""
        open()
        if(!service.configured && mode.currentIndex!==2)configureApi()
    }
    onClosed:{
        service.panelOpen=false
        comparison.close();usagePanel.close();history.close();library.close();picker.close();confirmRemoval.close()
        streaming=false;following=false;previousAnswer="";question.clear()
        service.chat.reset()
        if(waiting)service.cancel()
        waiting=false
        setup=false
        probing=false
        secret.clear()
        source.clear()
        request.clear()
        result.clear()
        items.clear()
        vision.clear()
    }
    Dialogs.FileDialog{
        id:picker;nameFilters:["图片 (*.png *.jpg *.jpeg *.webp *.bmp)"]
        onAccepted:if(sheet.visible && (sheet.visual || sheet.preview))sheet.vision.file(selectedFile)
    }
    PromptLibrary{id:library;onChosen:value=>request.text=value}
    ListModel{id:items}
    Connections {
        target:sheet.service
        function onPartial(value){
            if(!sheet.waiting || sheet.probing || !sheet.reporting)return
            sheet.streaming=true
            sheet.preview=true
            result.text=value
            result.cursorPosition=result.length
        }
        function onCompleted(message,rows,report){
            if(!sheet.waiting)return
            sheet.waiting=false
            sheet.error=message
            if(sheet.probing){
                sheet.probing=false
                sheet.notice=message?"":"接口已响应 · 生成结果仍需核对"
                return
            }
            if(message){
                if(sheet.following)result.text=sheet.previousAnswer
                else if(sheet.streaming)sheet.preview=false
                sheet.following=false;sheet.streaming=false
                return
            }
            attach.checked=false
            sheet.following=false;sheet.streaming=false
            sheet.previousAnswer="";question.clear()
            items.clear()
            for(let r of rows)items.append({chosen:true,title:r.text,due:r.due,clock:r.clock,lead:String(r.lead)})
            result.text=report
            result.cursorPosition=0
            sheet.preview=true
        }
    }
    ColumnLayout{
        anchors.fill:parent;spacing:7
        RowLayout{
            Label{elide:Text.ElideRight;text:sheet.setup?"API 设置":sheet.preview?(sheet.reporting?(sheet.service.chat.label||sheet.action)+" · 预览":"确认内容"):"AI 助手";font.bold:true;font.pixelSize:18;Layout.fillWidth:true}
            ActionShelf{objectName:"assistantAdvanced";visible:!sheet.preview&&!sheet.waiting&&!sheet.setup;text:"更多";label:"高级 AI 操作";cell:115
                GlassButton{objectName:"assistantApi";text:"API 设置";onClicked:sheet.configureApi()}
                GlassButton{objectName:"assistantUsage";text:"用量";onClicked:usagePanel.open()}
                GlassButton{objectName:"assistantCompare";visible:mode.currentIndex!==2&&sheet.service.models.length>1&&sheet.reporting&&!sheet.visual
                    text:"多选对比";enabled:!!source.text.trim()&&source.length<=12000
                    onClicked:comparison.begin(source.text,sheet.action,sheet.action==="对话"?"":request.text)}
            }
            GlassButton{visible:!sheet.preview && !sheet.waiting;text:"历史";onClicked:history.open()}
            GlassButton{visible:sheet.preview && !sheet.waiting && sheet.reporting && sheet.service.chat.messages.length>0
                text:"上下文";objectName:"showContext";onClicked:history.inspect(sheet.service.chat.preview(result.text))}
            GlassButton{visible:sheet.preview && !sheet.waiting;text:"返回";onClicked:{sheet.preview=false;sheet.error="";question.clear();sheet.service.chat.reset();attach.checked=false;vision.clear()}}
            GlassButton{text:sheet.waiting?"停止":"关闭";onClicked:if(sheet.waiting && !sheet.probing)sheet.stopWriting();else sheet.close()}
        }
        ColumnLayout{
            visible:sheet.setup;enabled:!sheet.waiting;Layout.fillWidth:true;Layout.fillHeight:true
            function applyApi(){
                sheet.error=sheet.adding?sheet.service.addModel(endpoint.text,modelName.text,secret.text,remember.checked):
                            sheet.service.configure(endpoint.text,modelName.text,secret.text,remember.checked)
                if(sheet.error)return false
                sheet.adding=false
                secret.clear()
                endpoint.text=sheet.service.endpoint
                return true
            }
            id:configuration
            RowLayout{
                GlassChoice{
                    id:providerBox;objectName:"providerBox";Layout.fillWidth:true
                    textRole:"name";model:sheet.providers
                    onActivated:index=>sheet.preset(index)
                }
                GlassButton{visible:sheet.service.configured;text:sheet.adding?"取消新增":"＋ 新增模型";onClicked:{
                    if(sheet.adding)sheet.configureApi()
                    else {sheet.adding=true;secret.clear();modelName.clear();providerBox.popup.open();sheet.notice="";sheet.error=""}
                }}
            }
            RowLayout{
                visible:sheet.service.canSave
                Label{text:"为当前 Windows 账户加密保存";Layout.fillWidth:true;color:Theme.ink}
                GlassSwitch{id:remember;objectName:sheet.detached?"deskRemember":sheet.fromClips?"clipRemember":sheet.compact?"floatRemember":"mainRemember"}
            }
            GlassField{id:endpoint;objectName:"apiEndpoint";readOnly:providerBox.currentIndex!==3;onTextEdited:{sheet.notice="";secret.clear()} Layout.fillWidth:true;placeholderText:"https://服务地址/v1";selectByMouse:true}
            GlassField{id:modelName;objectName:"apiModel";onTextEdited:sheet.notice="";Layout.fillWidth:true;placeholderText:"模型名称"}
            GlassField{id:secret;objectName:"apiSecret";onTextEdited:sheet.notice="";Layout.fillWidth:true;echoMode:TextInput.Password
                placeholderText:sheet.service.configured && endpoint.text===sheet.service.endpoint?"已配置 · 留空沿用原密钥":"API 密钥"
                inputMethodHints:Qt.ImhSensitiveData | Qt.ImhNoPredictiveText}
            Label{Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.secondary
                text:remember.checked?"应用后加密保存，升级和更换目录后自动读取。设置期间暂停采集。":
                     sheet.service.saved && !sheet.adding?"应用后移除此模型的本机存档，仅本次有效。":"仅本次运行有效。设置期间暂停剪贴板采集。"}
            RowLayout{
                Label{text:"测试会发固定短消息，可能收费。";font.pixelSize:11;color:Theme.secondary;Layout.fillWidth:true;wrapMode:Text.Wrap}
                GlassButton{
                enabled:!backend.offline; text:backend.offline?"离线版已停用联网测试":sheet.probing?"测试中…":"应用并测试连接"
                onClicked:{
                    if(!configuration.applyApi())return
                    sheet.probing=true;sheet.waiting=true;sheet.notice=""
                    sheet.service.generate("probe","probe",true)
                }
            }
            }
            Label{visible:!!sheet.notice;color:Theme.success;text:sheet.notice;Layout.fillWidth:true;wrapMode:Text.Wrap}
            Item{Layout.fillHeight:true}

            GlassDialog{
                id:confirmRemoval;parent:Overlay.overlay;anchors.centerIn:parent;modal:true
                title:"删除此模型及其密钥？";standardButtons:Dialog.Ok|Dialog.Cancel
                onAccepted:{
                    sheet.error=sheet.service.removeModel()
                    if(!sheet.error){sheet.configureApi();sheet.notice="已删除当前配置"}
                }
            }
            RowLayout{
                GlassButton{text:sheet.service.configured?"返回":"只用离线拆行";onClicked:{
                    if(!sheet.service.configured)mode.currentIndex=2
                    sheet.setup=false;secret.clear();sheet.error=""
                }}
                Item{Layout.fillWidth:true}
                GlassButton{visible:!sheet.adding && (sheet.service.configured || !!sheet.service.warning);text:"删除当前配置";onClicked:confirmRemoval.open()}
                GlassButton{text:"应用";accent:true;onClicked:{
                    if(configuration.applyApi()){sheet.setup=false;if(mode.currentIndex===2)mode.currentIndex=0}
                }}
            }
        }
        ColumnLayout{
            visible:!sheet.preview && !sheet.setup;enabled:!sheet.waiting
            Layout.fillWidth:true;Layout.fillHeight:true;spacing:6
            RowLayout{
                GlassChoice{id:mode;objectName:sheet.detached?"deskAiMode":sheet.fromClips?"clipAiMode":sheet.compact?"floatAiMode":"mainAiMode";onActivated:{sheet.error="";request.clear();if(!sheet.visual)sheet.vision.clear()} model:["提取待办","整理日报","离线拆行","生成周报","会议纪要","提炼要点","润色文字","译为智利西语","译为简体中文","自定义指令","图片识别","截图提取文字","直接对话"];Layout.fillWidth:true}

            }
            RowLayout{
                visible:mode.currentIndex!==2 && sheet.service.models.length>1;Layout.fillWidth:true
                GlassChoice{
                    objectName:"aiModels";Layout.fillWidth:true;model:sheet.service.models;currentIndex:sheet.service.modelIndex
                    onActivated:{sheet.error=sheet.service.switchModel(currentIndex);currentIndex=Qt.binding(()=>sheet.service.modelIndex)}
                }

            }
            Label{
                Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.secondary;textFormat:Text.PlainText
                text:mode.currentIndex===2?"不联网。每行一条，可写「明天下午3点 提前15分钟 核对库存」。":
                     sheet.visual?"发送预览图片、要求和时间，需视觉模型，可能收费。":
                     "发送原文、要求和时间，可能收费。"
            }
            Label{visible:mode.currentIndex!==2;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText
                text:sheet.service.endpoint+" · "+sheet.service.model;font.pixelSize:12;color:Theme.accent}
            RowLayout{
                visible:sheet.reporting && sheet.action!=="对话"
                GlassField{
                    id:request;objectName:"aiInstructions"
                    Layout.fillWidth:true;maximumLength:600
                    placeholderText:sheet.action==="自定义"?"填写处理要求":"补充要求（可选）"
                }
                GlassButton{text:"提示词";onClicked:library.showList(request.text)}
            }
            ColumnLayout{
                visible:sheet.visual;Layout.fillHeight:true;Layout.fillWidth:true
                RowLayout{
ActionShelf{label:"图片操作"
                    GlassButton{text:"选图片";onClicked:picker.open()}
                    GlassButton{text:"粘贴截图";onClicked:sheet.vision.clipboard()}
                    GlassButton{text:"移除";enabled:!!sheet.vision.preview || sheet.vision.busy;onClicked:sheet.vision.clear()}
}
                }
                Image{Layout.fillHeight:true;Layout.fillWidth:true;Layout.minimumHeight:20;Layout.minimumWidth:20
                    fillMode:Image.PreserveAspectFit;cache:false;source:sheet.visual?sheet.vision.preview:""}
                Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;font.pixelSize:12
                    text:sheet.vision.status||"可先按 Win + Shift + S 截图，再点粘贴截图"}
            }
            ScrollView{
                visible:!sheet.visual;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                TextArea{
                    id:source;objectName:sheet.detached?"deskAiSource":sheet.fromClips?"clipAiSource":sheet.compact?"floatAiSource":"mainAiSource"
                    wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;selectByMouse:true
                    color:Theme.ink;placeholderText:sheet.action==="对话"?"输入你的问题…":"粘贴文字，或选择当前记录中的内容再打开";padding:10
                    background:Rectangle{radius:13;color:Theme.paper}
                }
            }
            RowLayout{
                GlassButton{
                    visible:backend.kind==="notes" && !sheet.fromClips && !sheet.visual
                    text:sheet.action==="周报"?"汇总所选周":"填入整页";enabled:!source.text
                    onClicked:source.text=sheet.action==="周报"?backend.tools.report("周报"):backend.noteText
                }
                Label{text:sheet.visual?"":source.length+(source.length>12000?" / 12000":" 字");color:source.length>12000?Theme.warning:Theme.secondary;Layout.fillWidth:true}
                GlassButton{
                    objectName:sheet.detached?"deskAiRun":sheet.fromClips?"clipAiRun":sheet.compact?"floatAiRun":"mainAiRun"
                    accent:true;enabled:(sheet.visual?!!sheet.vision.preview:!!source.text.trim() && source.length<=12000) && !sheet.service.busy
                    text:sheet.waiting?"处理中…":mode.currentIndex===2?"拆分预览":sheet.visual?"发送这张图片":"发送给 API"
                    onClicked:{
                        sheet.waiting=true;sheet.error=""
                        if(sheet.visual)sheet.service.inspectImage(sheet.action,request.text)
                        else if(sheet.reporting)sheet.service.writeText(source.text,sheet.action,sheet.action==="对话"?"":request.text)
                        else sheet.service.generate(source.text,mode.currentIndex===2?"rules":"api",false)
                    }
                }
            }
        }
        ColumnLayout{
            visible:sheet.preview && !sheet.reporting;Layout.fillWidth:true;Layout.fillHeight:true
            RowLayout{
                Label{text:"添加到"}
                GlassChoice{id:destination;Layout.fillWidth:true;model:backend.tools.spacePages.filter(p=>p.kind==="tasks");textRole:"title";valueRole:"id"}
            }
            ListView{
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:6;model:items
                delegate:Rectangle{
                    required property int index
                    required property string title
                    required property bool chosen
                    required property string due
                    required property string clock
                    required property string lead
                    radius:14;color:"transparent";EntryRule{}
                width:ListView.view.width;height:122
                    ColumnLayout{
                        anchors.fill:parent;anchors.margins:7;spacing:3
                        RowLayout{
                            GlassCheck{checked:chosen;onClicked:items.setProperty(index,"chosen",checked)}
                            GlassField{Layout.fillWidth:true;text:title;onTextEdited:items.setProperty(index,"title",text)}
                        }
                        RowLayout{
                            GlassField{Layout.fillWidth:true;Layout.minimumWidth:105;text:due;placeholderText:"年-月-日";onTextEdited:items.setProperty(index,"due",text)}
                            GlassField{Layout.preferredWidth:80;text:clock;placeholderText:"时间";onTextEdited:items.setProperty(index,"clock",text)}
                            GlassField{Layout.preferredWidth:65;text:lead;placeholderText:"提前";onTextEdited:items.setProperty(index,"lead",text)}
                        }
                        Label{Layout.fillWidth:true;color:Theme.secondary;font.pixelSize:11;text:clock?backend.remindAt(due,clock,Number(lead)||0):"无定时提醒"}
                    }
                }
            }
            Label{text:"日期 · 时间 · 提前分钟    相同条目自动合并";font.pixelSize:11;color:Theme.secondary}
            GlassButton{
                objectName:sheet.detached?"deskAiAdd":sheet.fromClips?"clipAiAdd":sheet.compact?"floatAiAdd":"mainAiAdd"
                Layout.fillWidth:true;text:"添加勾选的待办";accent:true
                onClicked:{
                    let rows=[]
                    for(let i=0;i<items.count;i++){
                        let r=items.get(i)
                        if(r.chosen)rows.push({text:r.title,due:r.due,clock:r.clock,lead:/^[0-9]{1,5}$/.test(r.lead)?Number(r.lead):-1})
                    }
                    if(!rows.length){sheet.error="请勾选要添加的事项";return}
                    if(destination.currentValue && sheet.service.add(rows,destination.currentValue))sheet.close()
                    else sheet.error="请检查目标页、标题、日期、时间和提前分钟"
                }
            }
        }
        ScrollView{
            visible:sheet.preview && sheet.reporting;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            TextArea{id:result;readOnly:sheet.waiting;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;selectByMouse:true;color:Theme.ink;padding:10
                background:Rectangle{radius:14;color:Theme.paper}}
        }
        Label{
            visible:sheet.preview && sheet.reporting;Layout.fillWidth:true;elide:Text.ElideRight
            textFormat:Text.PlainText;color:Theme.secondary;font.pixelSize:11
            text:sheet.waiting?"正在生成…":sheet.service.chat.warning||("追问含近期文字 · "+sheet.service.endpoint+" · "+sheet.service.model)
        }
        RowLayout{
            visible:sheet.preview && sheet.reporting && !sheet.waiting && sheet.service.chat.messages.length>0
            Image{visible:!!sheet.vision.preview;source:visible?sheet.vision.preview:"";Layout.preferredWidth:44;Layout.preferredHeight:36;fillMode:Image.PreserveAspectFit;cache:false}
            GlassCheck{id:attach;visible:!!sheet.vision.preview;text:"附图";enabled:!sheet.vision.busy}
            GlassButton{text:sheet.vision.preview?"换图":"加图";onClicked:{attach.checked=false;picker.open()}}
            GlassButton{text:"粘贴图";onClicked:{attach.checked=false;sheet.vision.clipboard()}}
            Label{visible:!sheet.vision.preview;Layout.fillWidth:true;text:sheet.vision.status;color:Theme.secondary;elide:Text.ElideRight}
        }
        RowLayout{
            visible:sheet.preview && sheet.reporting && !sheet.waiting && sheet.service.chat.messages.length>0
            GlassField{id:question;objectName:"followQuestion";Layout.fillWidth:true;maximumLength:2000;placeholderText:"继续追问…";onAccepted:if(ask.enabled)ask.clicked()}
            GlassButton{id:ask;text:attach.checked && sheet.vision.preview?"附图追问":"发送追问";accent:true;enabled:!sheet.vision.busy && !!question.text.trim() && !!result.text.trim() && !sheet.waiting
                onClicked:{
                    sheet.error=""
                    sheet.previousAnswer=result.text
                    sheet.following=true
                    sheet.waiting=true
                    sheet.service.follow(question.text,result.text,attach.checked && !!sheet.vision.preview)
                }}
        }
        RowLayout{
            visible:sheet.preview && sheet.reporting && !sheet.waiting
ActionShelf{label:"处理结果"
            GlassButton{text:"复制";enabled:!!result.text.trim();onClicked:backend.copyClip(result.text)}
            GlassButton{text:"拆待办";enabled:!!result.text.trim();onClicked:sheet.reuse(0)}
            GlassButton{text:"再加工";enabled:!!result.text.trim();onClicked:sheet.reuse(9)}
            GlassButton{visible:backend.kind==="notes" && !sheet.fromClips;text:"追加记录";accent:true;onClicked:{
                if(sheet.service.appendReport(result.text,sheet.sourcePage,sheet.sourceDay))sheet.close()
                else sheet.error="页面已变化或保存失败，请复制保留结果"
            }}
}
        }
        Label{visible:!!sheet.error;text:sheet.error;color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap}
    }
}
