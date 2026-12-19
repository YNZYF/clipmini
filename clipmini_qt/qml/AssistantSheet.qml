import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: sheet
    objectName:fromClips?"clipAssistant":compact?"floatAssistant":"mainAssistant"
    property bool compact:false
    property var service:backend.assistant
    property bool probing:false
    property string notice:""
    property bool setup:false
    onSetupChanged:service.editing(setup)
    function configureApi(){
        endpoint.text=service.endpoint
        modelName.text=service.model
        remember.checked=service.canSave && (!service.configured || service.saved)
        secret.clear()
        error=service.warning
        setup=true
    }
    property bool preview:false
    property bool reporting:mode.currentIndex!==0 && mode.currentIndex!==2
    readonly property var actions:["待办","日报","离线","周报","纪要","摘要","润色","西语","中文","自定义"]
    readonly property string action:actions[mode.currentIndex]||"待办"
    property bool fromClips:false
    function reuse(index){
        request.clear()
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
    anchors.centerIn:parent
    modal:true
    closePolicy:Popup.CloseOnEscape
    width:Math.min(560,parent.width-18)
    height:Math.min(590,parent.height-18)
    padding:14
    background:Rectangle{color:Theme.sheet;radius:22;border.color:Theme.stroke}
    function begin(selection){
        if(service.busy)return
        notice=""
        setup=false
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
        if(waiting)service.cancel()
        waiting=false
        setup=false
        probing=false
        secret.clear()
        source.clear()
        request.clear()
        result.clear()
        items.clear()
    }
    ListModel{id:items}
    Connections {
        target:sheet.service
        function onCompleted(message,rows,report){
            if(!sheet.waiting)return
            sheet.waiting=false
            sheet.error=message
            if(sheet.probing){
                sheet.probing=false
                sheet.notice=message?"":"接口已响应 · 生成结果仍需核对"
                return
            }
            if(message)return
            items.clear()
            for(let r of rows)items.append({chosen:true,title:r.text,due:r.due,clock:r.clock,lead:String(r.lead)})
            result.text=report
            sheet.preview=true
        }
    }
    ColumnLayout{
        anchors.fill:parent;spacing:7
        RowLayout{
            Label{text:sheet.setup?"API 设置":sheet.preview?(sheet.reporting?sheet.action+" · 预览":"确认内容"):"AI 助手";font.bold:true;font.pixelSize:18;Layout.fillWidth:true}
            GlassButton{visible:sheet.preview;text:"返回";onClicked:{sheet.preview=false;sheet.error=""}}
            GlassButton{text:sheet.waiting?"取消请求":"关闭";onClicked:sheet.close()}
        }
        ColumnLayout{
            visible:sheet.setup;enabled:!sheet.waiting;Layout.fillWidth:true;Layout.fillHeight:true
            function applyApi(){
                sheet.error=sheet.service.configure(endpoint.text,modelName.text,secret.text,remember.checked)
                if(sheet.error)return false
                secret.clear()
                endpoint.text=sheet.service.endpoint
                return true
            }
            id:configuration
            Label{text:"兼容 OpenAI Chat Completions 的接口";font.bold:true}
            RowLayout{
                visible:sheet.service.canSave
                Label{text:"在此电脑加密保存";Layout.fillWidth:true;color:Theme.ink}
                GlassSwitch{id:remember;objectName:sheet.fromClips?"clipRemember":sheet.compact?"floatRemember":"mainRemember"}
            }
            GlassField{id:endpoint;onTextEdited:{sheet.notice="";secret.clear()} Layout.fillWidth:true;placeholderText:"https://服务地址/v1";selectByMouse:true}
            GlassField{id:modelName;onTextEdited:sheet.notice="";Layout.fillWidth:true;placeholderText:"模型名称"}
            GlassField{id:secret;onTextEdited:sheet.notice="";Layout.fillWidth:true;echoMode:TextInput.Password
                placeholderText:sheet.service.configured && endpoint.text===sheet.service.endpoint?"已配置 · 留空沿用原密钥":"API 密钥"
                inputMethodHints:Qt.ImhSensitiveData | Qt.ImhNoPredictiveText}
            Label{Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.secondary
                text:remember.checked?"应用后由 Windows 当前用户加密保存，下次自动读取。设置期间暂停采集。":
                     sheet.service.saved?"应用后删除本机加密配置，本次运行仍可使用。":"仅本次运行有效。设置期间暂停剪贴板采集。"}
            Label{text:"测试仅发一条固定短消息，可能产生 API 费用。";font.pixelSize:11;color:Theme.secondary;Layout.fillWidth:true;wrapMode:Text.Wrap}
            GlassButton{
                text:sheet.probing?"测试中…":"应用并测试连接"
                onClicked:{
                    if(!configuration.applyApi())return
                    sheet.probing=true;sheet.waiting=true;sheet.notice=""
                    sheet.service.generate("probe","probe",true)
                }
            }
            Label{visible:!!sheet.notice;color:Theme.success;text:sheet.notice;Layout.fillWidth:true;wrapMode:Text.Wrap}
            Item{Layout.fillHeight:true}
            GlassButton{visible:sheet.service.configured || !!sheet.service.warning;text:"清除本机密钥";onClicked:{
                secret.clear();sheet.error=sheet.service.forget()
                sheet.notice=sheet.error?"":"已清除密钥"
            }}
            RowLayout{
                GlassButton{text:sheet.service.configured?"返回":"只用离线拆行";onClicked:{
                    if(!sheet.service.configured)mode.currentIndex=2
                    sheet.setup=false;secret.clear();sheet.error=""
                }}
                Item{Layout.fillWidth:true}
                GlassButton{text:"应用";accent:true;onClicked:{
                    if(configuration.applyApi()){sheet.setup=false;if(mode.currentIndex===2)mode.currentIndex=0}
                }}
            }
        }
        ColumnLayout{
            visible:!sheet.preview && !sheet.setup;enabled:!sheet.waiting
            Layout.fillWidth:true;Layout.fillHeight:true;spacing:6
            RowLayout{
                GlassChoice{id:mode;objectName:sheet.fromClips?"clipAiMode":sheet.compact?"floatAiMode":"mainAiMode";onActivated:{sheet.error="";request.clear()} model:["提取待办","整理日报","离线拆行","生成周报","会议纪要","提炼要点","润色文字","译为智利西语","译为简体中文","自定义指令"];Layout.fillWidth:true}
                GlassButton{text:sheet.service.saved?"API · 已加密":"API 设置";onClicked:sheet.configureApi()}
            }
            Label{
                Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.secondary;textFormat:Text.PlainText
                text:mode.currentIndex===2?"不联网。每行一条，可写「明天下午3点 提前15分钟 核对库存」。":
                     "发送原文、处理要求和当前时间，可能产生费用。模型为 "+sheet.service.model
            }
            Label{visible:mode.currentIndex!==2;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText
                text:sheet.service.endpoint;font.pixelSize:12;color:Theme.accent}
            GlassField{
                id:request;objectName:"aiInstructions"
                Layout.fillWidth:true;maximumLength:600
                visible:sheet.reporting
                placeholderText:sheet.action==="自定义"?"输入处理要求，如整理为客户回复":"补充要求（可选），如控制在 150 字"
            }
            ScrollView{
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                TextArea{
                    id:source;objectName:sheet.fromClips?"clipAiSource":sheet.compact?"floatAiSource":"mainAiSource"
                    wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;selectByMouse:true
                    color:Theme.ink;placeholderText:"粘贴文字，或选择当前记录中的内容再打开";padding:10
                    background:Rectangle{radius:13;color:Theme.paper}
                }
            }
            RowLayout{
                GlassButton{
                    visible:backend.kind==="notes" && !sheet.fromClips
                    text:sheet.action==="周报"?"汇总所选周":"填入整页";enabled:!source.text
                    onClicked:source.text=sheet.action==="周报"?backend.tools.report("周报"):backend.noteText
                }
                Label{text:source.length+(source.length>12000?" / 12000":" 字");color:source.length>12000?Theme.warning:Theme.secondary;Layout.fillWidth:true}
                GlassButton{
                    objectName:sheet.fromClips?"clipAiRun":sheet.compact?"floatAiRun":"mainAiRun"
                    accent:true;enabled:!!source.text.trim() && source.length<=12000 && !sheet.service.busy
                    text:sheet.waiting?"处理中…":mode.currentIndex===2?"拆分预览":"发送给 API"
                    onClicked:{
                        sheet.waiting=true;sheet.error=""
                        if(sheet.reporting)sheet.service.writeText(source.text,sheet.action,request.text)
                        else sheet.service.generate(source.text,mode.currentIndex===2?"rules":"api",false)
                    }
                }
            }
        }
        ColumnLayout{
            visible:sheet.preview && !sheet.reporting;Layout.fillWidth:true;Layout.fillHeight:true
            RowLayout{
                Label{text:"添加到"}
                GlassChoice{id:destination;Layout.fillWidth:true;model:backend.pages.filter(p=>p.kind==="tasks");textRole:"title";valueRole:"id"}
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
                    radius:14;color:Theme.card;width:ListView.view.width;height:122
                    ColumnLayout{
                        anchors.fill:parent;anchors.margins:7;spacing:3
                        RowLayout{
                            CheckBox{checked:chosen;onClicked:items.setProperty(index,"chosen",checked)}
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
                objectName:sheet.fromClips?"clipAiAdd":sheet.compact?"floatAiAdd":"mainAiAdd"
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
            TextArea{id:result;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;selectByMouse:true;color:Theme.ink;padding:10
                background:Rectangle{radius:14;color:Theme.paper}}
        }
        RowLayout{
            visible:sheet.preview && sheet.reporting
            GlassButton{text:"复制";enabled:!!result.text.trim();onClicked:backend.copyClip(result.text)}
            GlassButton{text:"拆待办";enabled:!!result.text.trim();onClicked:sheet.reuse(0)}
            GlassButton{text:"再加工";enabled:!!result.text.trim();onClicked:sheet.reuse(9)}
            GlassButton{visible:backend.kind==="notes" && !sheet.fromClips;text:"追加记录";accent:true;onClicked:{
                if(sheet.service.appendReport(result.text,sheet.sourcePage,sheet.sourceDay))sheet.close()
                else sheet.error="页面已变化或保存失败，请复制保留结果"
            }}
        }
        Label{visible:!!sheet.error;text:sheet.error;color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap}
    }
}
