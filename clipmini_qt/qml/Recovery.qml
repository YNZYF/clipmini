import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:root
    objectName:"recoveryPage"
    spacing:7
    property var item:null
    property string feedback:""
    property var allVersions:[]
    property bool customOrder:false
    property string category:"全部"
    function placement(){return {title:"恢复中心",scope:"recovery",rows:list.model.map(t=>({uid:t.uid,title:t.excerpt,kind:t.stamp+" · "+t.title}))}}
    function openPlaced(uid){const row=list.model.find(t=>t.uid===uid);if(row)openPreview(row)}
    function openPreview(row){
        item=row;preview.text=backend.tools.versionPreview(row.uid,query.text);feedback=""
    }
    function closePreview(){item=null;preview.clear();feedback=""}
    function refresh(){
        if(!visible)return
        const order=backend.tools.readPlacement("recovery-order").order||[]
        const rank=new Map(order.map((k,i)=>[k,i]))
        customOrder=order.length>0
        allVersions=backend.tools.versions(query.text.trim()).slice()
        allVersions.sort((a,b)=>customOrder?((rank.get(a.uid)??-1)-(rank.get(b.uid)??-1)||b.savedStamp-a.savedStamp):b.savedStamp-a.savedStamp||b.uid-a.uid)
        applyFilter();closePreview()
    }
    function applyFilter(){
        list.model=category==="全部"?allVersions:allVersions.filter(r=>r.kind===category)
        list.currentIndex=list.count?0:-1
    }
    function reorder(from,to){
        let a=list.model.slice()
        a.splice(to,0,a.splice(from,1)[0])
        let ids=new Set(a.map(r=>r.uid)),n=0
        // Resolve the complete order only when a user actually reorders a
        // filtered result. Other queries never deserialize an extra copy.
        const all=backend.tools.versions("")
        const previous=backend.tools.readPlacement("recovery-order").order||[]
        const rank=new Map(previous.map((k,i)=>[k,i]))
        all.sort((x,y)=>(rank.get(x.uid)??-1)-(rank.get(y.uid)??-1)||y.savedStamp-x.savedStamp||y.uid-x.uid)
        const keys=all.map(r=>ids.has(r.uid)?a[n++].uid:r.uid)
        if(backend.tools.storePlacement("recovery-order",{order:keys}))refresh()
    }
    function confirmRecovery(row){
        restorePrompt.row=row;restorePrompt.open()
    }
    onVisibleChanged:{
        if(visible)refresh()
        else {delay.stop();remove.close();restorePrompt.close();closePreview();allVersions=[];list.model=[]}
    }
    RowLayout{
        visible:!root.item;Layout.fillWidth:true;spacing:6
        GlassField{
            id:query;objectName:"recoveryQuery";Accessible.name:"搜索历史版本";Layout.fillWidth:true;Layout.minimumWidth:85
            placeholderText:"搜索历史、日期、页面或正文";onTextEdited:delay.restart()
            onTextChanged:if(!activeFocus)delay.restart()
            Keys.onDownPressed:e=>{if(list.count){list.currentIndex=Math.min(list.count-1,list.currentIndex+1);list.positionViewAtIndex(list.currentIndex,ListView.Contain);e.accepted=true}}
            Keys.onUpPressed:e=>{if(list.count){list.currentIndex=Math.max(0,list.currentIndex-1);list.positionViewAtIndex(list.currentIndex,ListView.Contain);e.accepted=true}}
            onAccepted:{if(delay.running){delay.stop();root.refresh()}if(list.count)root.openPreview(list.model[Math.max(0,list.currentIndex)])}
            Timer{id:delay;interval:180;onTriggered:root.refresh()}
        }
        GlassChoice{objectName:"recoveryCategory";model:["全部","记录版本","已清空记录","已删除待办"];currentIndex:model.indexOf(root.category);Layout.preferredWidth:root.width<540?104:120;onActivated:{root.category=currentText;root.applyFilter()}}
        GlassButton{objectName:"recoveryRefresh";text:"刷新";quiet:true;onClicked:root.refresh()}
    }
    RowLayout{
        visible:!root.item;Layout.fillWidth:true;spacing:6
        Label{text:"历史版本";font.bold:true;font.pixelSize:12;color:Theme.ink}
        Label{text:list.count+" 项";font.pixelSize:11;color:Theme.secondary}
        Item{Layout.fillWidth:true}
        GlassButton{objectName:"restoreChronology";visible:root.customOrder;text:"恢复日期顺序";quiet:true;font.pixelSize:11;implicitHeight:24;padding:3
            onClicked:if(backend.tools.storePlacement("recovery-order",{}))root.refresh()}
        Label{text:"本机 · 30天 / 300项";font.pixelSize:11;color:Theme.hint}
    }
    ListView{
        id:list;property var orderBoard:HoldOrder{host:list}
        objectName:"versionList";Layout.fillHeight:true;Layout.fillWidth:true;spacing:3;clip:true
        visible:!root.item;currentIndex:-1
        ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
        Label{anchors.centerIn:parent;visible:list.count===0;text:"暂无匹配的历史版本";color:Theme.secondary}
        delegate:Item{
            id:versionRow
            required property var modelData
            required property int index
            readonly property bool sectionStart:!root.customOrder&&(index===0||list.model[index-1]?.savedDay!==modelData.savedDay)
            z:versionRail.moving?10:1
            transform:OrderShift{rail:versionRail}
            width:ListView.view.width-6;height:rowCard.height+(sectionStart?25:0)
            Label{
                visible:versionRow.sectionStart;text:versionRow.modelData.savedDay
                anchors.left:parent.left;anchors.leftMargin:5;anchors.top:parent.top;anchors.topMargin:4
                color:Theme.secondary;font.pixelSize:12;font.bold:true
            }
            Rectangle{
                id:rowCard;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;height:57;radius:10
                color:hover.hovered||list.currentIndex===versionRow.index&&query.activeFocus?Theme.hover:Theme.card
                HoverHandler{id:hover}
                SwipeRail{
                    id:versionRail;anchors.fill:parent;orderBoard:list.orderBoard;rowIndex:versionRow.index;tag:"recovery"
                    canPin:false;canDelete:false;caption:versionRow.modelData.excerpt
                    tools:["预览","复制","恢复副本"]
                    onAction:label=>{
                        let r=versionRow.modelData
                        if(label==="复制")backend.copyPlain(backend.tools.versionText(r.uid))
                        else if(label==="恢复副本")root.confirmRecovery(r)
                        else root.openPreview(r)
                    }
                    onDropped:i=>root.reorder(versionRow.index,i)
                }
                RowLayout{
                    anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:7;anchors.topMargin:4;anchors.bottomMargin:4;spacing:8
                    opacity:1-versionRail.openFraction
                    Rectangle{
                        Layout.preferredWidth:versionRow.modelData.kind==="记录版本"?54:66;Layout.preferredHeight:23;radius:6
                        color:versionRow.modelData.kind==="已删除待办"?Theme.pinButton:Theme.field
                        Label{anchors.centerIn:parent;text:versionRow.modelData.kind;font.pixelSize:11;color:versionRow.modelData.kind==="已删除待办"?Theme.success:Theme.accent}
                    }
                    ColumnLayout{
                        Layout.fillWidth:true;Layout.minimumWidth:0;spacing:2
                        SearchMark{Layout.fillWidth:true;plain:versionRow.modelData.excerpt||"空版本";needle:query.text;font.pixelSize:14;font.weight:Font.Medium}
                        SearchMark{Layout.fillWidth:true;plain:versionRow.modelData.title+" · "+(versionRow.modelData.day?"原记录 "+versionRow.modelData.day:"未排期");needle:query.text;color:Theme.secondary;font.pixelSize:11}
                        TapHandler{enabled:!versionRail.moving&&!versionRail.reveal;onTapped:{list.currentIndex=versionRow.index;root.openPreview(versionRow.modelData)}}
                    }
                    Label{Layout.preferredWidth:root.customOrder?108:57;text:root.customOrder?versionRow.modelData.stamp:versionRow.modelData.savedTime.slice(0,5);horizontalAlignment:Text.AlignRight;font.pixelSize:11;color:Theme.hint;elide:Text.ElideRight}
                    GlassButton{objectName:"versionPreview"+versionRow.index;text:"预览";quiet:true;implicitHeight:28;font.pixelSize:12;padding:4;onClicked:root.openPreview(versionRow.modelData)}
                    MoveGrip{rail:versionRail;objectName:"versionActionGrip"+versionRow.index;implicitWidth:25;implicitHeight:28}
                }
            }
        }
    }
    RowLayout{
        visible:!!root.item;Layout.fillWidth:true;spacing:8
        GlassButton{objectName:"recoveryBack";text:"‹ 历史";quiet:true;onClicked:root.closePreview()}
        ColumnLayout{
            Layout.fillWidth:true;spacing:2
            Label{Layout.fillWidth:true;text:root.item?root.item.kind+" · "+root.item.title:"";textFormat:Text.PlainText;elide:Text.ElideRight;font.pixelSize:16;font.bold:true;color:Theme.ink}
            Label{Layout.fillWidth:true;text:root.item?"保存于 "+root.item.savedDay+" "+root.item.savedTime+" · "+(root.item.day?"原记录 "+root.item.day:"未排期"):"";textFormat:Text.PlainText;color:Theme.secondary;elide:Text.ElideRight;font.pixelSize:11}
        }
    }
    ScrollView{
        id:entryScroll;visible:!!root.item;clip:true;Layout.fillHeight:true;Layout.fillWidth:true
        TextArea{id:preview;objectName:"recoveryPreview";readOnly:true;selectByMouse:true;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;color:Theme.ink;font.pixelSize:15;padding:14;background:Rectangle{color:Theme.paper;radius:14}}
    }
    Label{visible:!!root.item;Layout.fillWidth:true;wrapMode:Text.Wrap;text:"仅保存在本机。恢复会新增副本，不覆盖当前记录；启用同步时该副本会同步。";color:Theme.secondary;font.pixelSize:11}
    RowLayout{
        visible:!!root.item;Layout.fillWidth:true
        GlassButton{objectName:"purgeHistory";text:"永久删除";destructive:true;onClicked:remove.open()}
        Item{Layout.fillWidth:true}
        GlassButton{objectName:"copyHistory";text:"复制全文";onClicked:if(root.item)backend.copyPlain(backend.tools.versionText(root.item.uid))}
        GlassButton{objectName:"restoreHistory";text:"恢复副本";accent:true;onClicked:root.confirmRecovery(root.item)}
    }
    Label{visible:!!text;text:root.feedback;color:Theme.warning}
    GlassDialog{
        id:restorePrompt;objectName:"confirmRestoreVersion";parent:Overlay.overlay;anchors.centerIn:parent;modal:true
        property var row:null
        title:"恢复为副本？";standardButtons:Dialog.Ok|Dialog.Cancel
        width:Math.min(410,parent.width-26);height:176
        contentItem:Label{text:"将所选历史版本新增为副本，当前内容和历史原件都会保留。启用同步时，副本将按现有设置同步。";wrapMode:Text.Wrap;color:Theme.ink;textFormat:Text.PlainText}
        onAccepted:{
            if(row&&backend.tools.recover(row.uid))root.refresh()
            else root.feedback="无法恢复，请刷新后重试"
        }
        onClosed:row=null
    }
    GlassDialog{id:remove;objectName:"confirmPurgeVersion";parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"永久删除这一条本机历史？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(root.item&&backend.tools.purgeVersion(root.item.uid))root.refresh();else root.feedback="删除失败"}
}
