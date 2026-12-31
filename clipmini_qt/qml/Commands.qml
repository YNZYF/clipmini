import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id:box
    objectName:"commands"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true;focus:true;padding:16
    width:Math.min(610,parent.width-40);height:Math.min(492,parent.height-48)
    property var host
    property var actions:[
        ["今日记录","notes","写记录 日报"],["待办事项","tasks","任务 提醒"],
        ["剪贴板","clips","复制 图片"],["今时今日","每日回顾","每日回顾 时间轴 日历 星座"],["全局搜索","全局搜索","查找 搜索"],["格式转换","格式转换","转盘 文件 convert conversion"],["恢复中心","恢复中心","版本 找回"],
        ["灵机一动","灵机一动","收集 灵感"],["备忘录","备忘录","笔记"],["常用语","常用语","短语"],["今日记录 · 工作报表","reports","日报 周报 月报"],
        ["独立 AI 对话","ai","聊天"],["全局搜索 · 资料问答","knowledge","检索 知识库"],["截图","screenshot","截取 屏幕"],["番茄计时","focus","专注 番茄专注 休息"],["贴签与分区","pins","桌面"],["复制日报","dailyCopy","报表"],["收起到悬浮窗","float","贴边"],
        ["设置","settings","外观 快捷键"]]
    function refresh(){
        let q=input.text.trim().toLowerCase()
        let rows=actions.filter(a=>(a[0]+" "+a[2]).toLowerCase().includes(q)).map(a=>({title:a[0],action:a[1],kind:"指令"}))
        for(let p of backend.pages.slice(2))if(p.title.toLowerCase().includes(q))rows.push({title:p.title,page:p.id,kind:"页面"})
        if(q)rows=rows.concat(backend.tools.search(q).slice(0,24))
        results.model=rows;results.currentIndex=rows.length?0:-1
    }
    function run(row){
        if(!row || !backend.flush())return
        close()
        if(row.action==="float"){host.openPanel();return}
        if(row.action==="ai"){host.openDesk();return}
        const tools={reports:"openReports",knowledge:"openKnowledge",screenshot:"openScreenshot",focus:"openFocus",pins:"openPins",dailyCopy:"copyDaily"}
        if(tools[row.action]){host[tools[row.action]]();return}
        if(row.action==="notes" || row.action==="tasks" || row.page){
            if(!backend.selectPage(row.page || (row.action==="notes"?"":"@tasks")))return
            if(row.action==="notes")backend.today()
        }else if(row.action){host.section=row.action;return}
        else{
            host.openResult(row.kind,row.value)
            if(row.kind==="剪贴板" || row.kind==="常用")backend.tools.message("已复制")
            return
        }
        host.section="workspace"
        host.focusEditor(row.kind,row.value)
    }
    function focusCommand(){
        if(!box.visible)return
        const win=input.Window.window
        if(win&&win!==box.host){win.raise();win.requestActivate()}
        input.forceActiveFocus()
    }
    onOpened:{input.clear();refresh();focusCommand();Qt.callLater(focusCommand)}
    onClosed:{delay.stop();results.model=[];input.clear()}
    Timer{id:delay;interval:140;onTriggered:if(box.visible)box.refresh()}
    popupType:Qt.platform.os==="windows" && Qt.platform.pluginName==="windows" ? Popup.Window : Popup.Item
    background:FrostPane{
        WindowCorners{host:box.contentItem.Window.window===box.host?null:box.contentItem.Window.window;radius:23}
    }
    RevealMotion{id:entry;enterTime:Theme.slide}
    onAboutToShow:entry.play(true,true)
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            GlassField{
                id:input;objectName:"commandInput";Layout.fillWidth:true;implicitHeight:46;font.pixelSize:17
                scale:Theme.press+(1-Theme.press)*entry.amount;opacity:.45+.55*entry.amount
                placeholderText:"搜索指令、记录、待办或剪贴板"
                onTextEdited:delay.restart()
                Keys.onDownPressed:if(results.count)results.currentIndex=(results.currentIndex+1)%results.count
                Keys.onUpPressed:if(results.count)results.currentIndex=(results.currentIndex+results.count-1)%results.count
                onAccepted:{if(delay.running){delay.stop();box.refresh()}box.run(results.model[results.currentIndex])}
            }
            GlassButton{text:"关闭";onClicked:box.close()}
        }
        ListView{
            id:results;clip:true;Layout.fillWidth:true;Layout.fillHeight:true;spacing:4
            highlightFollowsCurrentItem:false
            highlight:Rectangle{
                width:results.width;height:49;radius:14;color:Theme.highlight
                y:results.currentItem?results.currentItem.y:0
                Behavior on y{NumberAnimation{duration:Theme.duration;easing.type:Easing.OutCubic}}
            }
            onCurrentIndexChanged:if(currentIndex>=0)positionViewAtIndex(currentIndex,ListView.Contain)
            Label{visible:!results.count;anchors.centerIn:parent;color:Theme.secondary;text:"没有匹配项"}
            delegate:Rectangle{
                id:choice;required property var modelData;required property int index
                opacity:0
                transform:Translate{y:8*(1-choice.opacity)}
                SequentialAnimation on opacity {
                    PauseAnimation{duration:!delay.running && !input.text && choice.index<9?Theme.stagger*choice.index:0}
                    NumberAnimation{to:1;duration:Theme.duration;easing.type:Easing.OutCubic}
                }
                width:results.width;height:49;radius:14
                property bool focused:ListView.isCurrentItem
                color:focused?"transparent":hover.hovered?Theme.hover:Theme.card
                HoverHandler{id:hover}
                TapHandler{onTapped:box.run(choice.modelData)}
                RowLayout{
                    anchors.fill:parent;anchors.margins:11;spacing:12
                    Label{text:choice.modelData.kind;color:choice.focused?Theme.ink:Theme.accent}
                    Label{Layout.fillWidth:true;text:choice.modelData.title.slice(0,120).replace(/\s+/g," ");textFormat:Text.PlainText;color:choice.focused?Theme.ink:Theme.ink;elide:Text.ElideRight}
                    Label{text:choice.modelData.kind==="剪贴板"||choice.modelData.kind==="常用"?"复制":choice.modelData.detail?.slice(0,10)||"打开";textFormat:Text.PlainText;color:choice.focused?Theme.ink:Theme.secondary}
                }
            }
        }
        Label{text:"↑ ↓ 选择    回车执行    Esc 退出";color:Theme.secondary}
    }
}
