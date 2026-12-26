import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item{
    id:manager
    objectName:"pinManager"
    property var windows:({})
    property int count:backend.desktopPins.cards.length
    property int visibilityRevision:0
    readonly property int shownCount:{
        let revision=visibilityRevision
        return Object.keys(windows).filter(k=>windows[k].visible).length
    }
    readonly property bool hidden:count>0 && shownCount===0
    readonly property var filteredRows:{
        let q=search.text.trim().toLowerCase()
        let kind=["","text","image","task","zone"][filter.currentIndex]||""
        return backend.desktopPins.cards.filter(r=>
            (!kind||r.kind===kind)&&(!q||[r.text,(r.links||[]).map(l=>l.name).join(" "),r.due,r.clock,r.kind==="image"?"图片":r.kind==="task"?"待办":"文字"].join(" ").toLowerCase().includes(q)))
    }
    function sync(){
        let rows=backend.desktopPins.cards
        let active=Object.assign({},windows)
        for(let key of Object.keys(active)){
            if(!rows.some(r=>r.id===key)){
                active[key].hide();active[key].destroy();delete active[key]
            }
        }
        for(let row of rows){
            if(active[row.id]){if(row.kind==="task"||(row.kind==="zone" && JSON.stringify(active[row.id].row)!==JSON.stringify(row))||active[row.id].row.text!==row.text)active[row.id].row=row}
            else{
                let win=component.createObject(manager,{row:row})
                if(!win)continue
                win.initialize()
                active[row.id]=win
                if(!row.hidden)win.show()
            }
        }
        windows=active
    }
    function isShown(key){
        let revision=visibilityRevision
        return !!windows[key] && windows[key].visible
    }
    function showOne(key){
        let win=windows[key]
        if(win && backend.desktopPins.visibility(key,true)){win.show();win.raise();visibilityRevision++}
    }
    function hideOne(key){
        let win=windows[key]
        if(win && win.flushNote() && backend.desktopPins.visibility(key,false)){win.save();win.hide();visibilityRevision++}
    }
    function toggle(){
        let show=shownCount===0
        for(let key of Object.keys(windows)){
            let win=windows[key]
            if(show)showOne(key)
            else hideOne(key)
        }
        visibilityRevision++
    }
    function open(){search.text="";filter.currentIndex=0;panel.open()}
    function saveAll(){for(let key of Object.keys(windows)){if(!windows[key].flushNote())return false;windows[key].save()}return true}
    Component{id:component;DesktopCard{}}
    Component.onCompleted:sync()
    Connections{target:backend.desktopPins;function onChanged(){manager.sync()}}
    Popup{
        id:panel
        parent:Overlay.overlay;anchors.centerIn:parent
        modal:true;width:Math.min(560,parent.width-32);height:Math.min(480,parent.height-32)
        padding:16;background:SheetSurface{}
        ColumnLayout{
            anchors.fill:parent;spacing:10
            RowLayout{
                Layout.fillWidth:true;spacing:6
                ColumnLayout{
                    Layout.fillWidth:true;spacing:4
                    Label{text:"桌面贴签";font.weight:Font.DemiBold;font.pixelSize:19;color:Theme.ink}
                    Label{text:manager.count+" / 20 个 · 已显示 "+manager.shownCount;color:Theme.secondary;font.pixelSize:12}
                }
                GlassButton{quiet:true;text:"+ 分区";onClicked:if(backend.desktopPins.zone("新分区 "+(manager.count+1)))panel.close()}
                GlassButton{quiet:true;text:manager.hidden?"显示全部":"隐藏全部";enabled:manager.count>0;onClicked:manager.toggle()}
                PinAction{glyph:"close";text:"关闭管理";onClicked:panel.close()}
            }
            RowLayout{
                Layout.fillWidth:true;spacing:7
                TextField{
                    id:search;objectName:"pinSearch";Layout.fillWidth:true;implicitHeight:36
                    placeholderText:"搜索贴签内容";color:Theme.ink;placeholderTextColor:Theme.hint
                    font.pixelSize:13;selectByMouse:true;leftPadding:10
                    background:Rectangle{radius:10;color:Theme.field;border.color:search.activeFocus?Theme.ring:Theme.outline}
                }
                GlassChoice{id:filter;objectName:"pinFilter";model:["全部","文字","图片","待办","分区"];Layout.preferredWidth:108}
            }
            ListView{
                id:listing;objectName:"pinList";Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:5
                model:manager.filteredRows
                delegate:Rectangle{
                    id:entry;required property var modelData
                    width:ListView.view.width;height:64;radius:12;antialiasing:true
                    color:Theme.card;border.color:Theme.stroke
                    RowLayout{
                        anchors.fill:parent;anchors.margins:7;spacing:8
                        Rectangle{
                            Layout.preferredWidth:46;Layout.preferredHeight:46;radius:10;color:Theme.field
                            Image{anchors.fill:parent;anchors.margins:2;visible:entry.modelData.kind==="image";source:entry.modelData.image||"";fillMode:Image.PreserveAspectFit;sourceSize.width:100;sourceSize.height:100;asynchronous:true}
                            PinGlyph{anchors.centerIn:parent;visible:entry.modelData.kind!=="image";shape:entry.modelData.kind==="zone"?"text":entry.modelData.kind;ink:entry.modelData.kind==="task"?Theme.success:Theme.accent}
                        }
                        ColumnLayout{
                            Layout.fillWidth:true;spacing:3
                            Label{
                                Layout.fillWidth:true;color:Theme.ink;font.weight:Font.Medium;font.pixelSize:13
                                text:entry.modelData.kind==="image"?"图片贴签":(entry.modelData.text||"").replace(/\s+/g," ")
                                textFormat:Text.PlainText;elide:Text.ElideRight
                            }
                            Label{
                                Layout.fillWidth:true;color:entry.modelData.completed?Theme.success:Theme.hint;font.pixelSize:11;elide:Text.ElideRight
                                text:(entry.modelData.kind==="task"?(entry.modelData.missing?"原待办已删除":entry.modelData.completed?"已完成":"待办")+(entry.modelData.due?" · "+entry.modelData.due:""):entry.modelData.kind==="zone"?"分区":entry.modelData.kind==="image"?"图片":"文字")+" · "+(manager.isShown(entry.modelData.id)?"已显示":"已隐藏")
                            }
                        }
                        PinAction{
                            objectName:"pinVisibility"+entry.modelData.id
                            glyph:manager.isShown(entry.modelData.id)?"hide":"view";text:manager.isShown(entry.modelData.id)?"隐藏贴签":"显示贴签"
                            onClicked:if(manager.isShown(entry.modelData.id))manager.hideOne(entry.modelData.id);else manager.showOne(entry.modelData.id)
                        }
                        PinAction{glyph:"trash";text:"删除";danger:true;onClicked:{let k=entry.modelData.id;panel.close();manager.showOne(k);manager.windows[k].requestDelete()}}
                    }
                }
                Label{anchors.centerIn:parent;visible:listing.count===0;color:Theme.secondary;text:manager.count===0?"拖出剪贴板或待办即可创建贴签":"没有匹配的贴签"}
                ScrollBar.vertical:ScrollBar{}
            }
            Label{Layout.fillWidth:true;text:"贴签及其位置仅保存在本机。关闭后可点眼睛图标恢复。";color:Theme.secondary;font.pixelSize:12;wrapMode:Text.Wrap}
        }
    }
}
