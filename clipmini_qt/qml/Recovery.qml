import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:root
    function placement(){
        return {title:"恢复中心",scope:"recovery",rows:list.model.map(t=>({uid:t.uid,title:t.excerpt,kind:t.stamp+" · "+t.title}))}
    }
    function openPlaced(uid){
        let row=allVersions.find(t=>t.uid===uid)
        if(row){item=row;preview.text=backend.tools.versionText(uid);feedback=""}
    }
    property var item:null
    property string feedback:""
    property var allVersions:[]
    function refresh(){
        let rank=new Map((backend.tools.readPlacement("recovery-order").order||[]).map((k,i)=>[k,i]))
        allVersions=backend.tools.versions("").slice().sort((a,b)=>(rank.get(a.uid)??-1)-(rank.get(b.uid)??-1))
        if(!query.text.trim())list.model=allVersions
        else{
            let hits=new Set(backend.tools.versions(query.text.trim()).map(r=>r.uid))
            list.model=allVersions.filter(r=>hits.has(r.uid))
        }
        item=null
    }
    onVisibleChanged:if(visible)refresh()
    RowLayout{
        GlassField{id:query;Layout.fillWidth:true;placeholderText:"搜索版本、已删除待办、日期或页面";onTextEdited:delay.restart()
            Timer{id:delay;interval:180;onTriggered:root.refresh()}}
        GlassButton{text:"刷新";onClicked:root.refresh()}
    }
    Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.secondary;text:"仅保存在本机 · 最近 30 天，最多 300 项。恢复会新增副本，已开启同步时副本会同步。"}
    ListView{
        id:list;property var orderBoard:HoldOrder{host:list}
        objectName:"versionList";Layout.fillHeight:true;Layout.fillWidth:true;spacing:6;clip:true
        visible:!root.item
        Label{anchors.centerIn:parent;visible:list.count===0;text:"暂无匹配的历史版本";color:Theme.secondary}
        delegate:Rectangle{
            id:versionRow
            required property var modelData
            required property int index
            z:versionRail.moving?10:1
            transform:OrderShift{rail:versionRail}
            SwipeRail{
                id:versionRail;anchors.fill:parent;orderBoard:list.orderBoard;rowIndex:versionRow.index
                canPin:false;canDelete:false;caption:versionRow.modelData.excerpt
                tools:["预览","复制","恢复副本"]
                onAction:label=>{
                    let r=versionRow.modelData
                    if(label==="复制")backend.copyPlain(backend.tools.versionText(r.uid))
                    else if(label==="恢复副本"){
                        if(backend.tools.recover(r.uid))root.refresh()
                        else root.feedback="无法恢复，请刷新后重试"
                    }else{root.item=r;preview.text=backend.tools.versionText(r.uid);root.feedback=""}
                }
                onDropped:i=>{
                    let a=list.model.slice()
                    a.splice(i,0,a.splice(versionRow.index,1)[0])
                    let ids=new Set(a.map(r=>r.uid)),n=0
                    let keys=root.allVersions.map(r=>ids.has(r.uid)?a[n++].uid:r.uid)
                    if(backend.tools.storePlacement("recovery-order",{order:keys}))root.refresh()
                }
            }
            width:ListView.view.width;height:82;radius:16;color:"transparent"
            EntryRule{}
            HoverHandler{id:hover}
            MoveGrip{id:versionMove;rail:versionRail;objectName:"versionMove"+versionRow.index;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter}
            ActionGrip{rail:versionRail;objectName:"versionActionGrip"+versionRow.index;anchors.right:versionMove.left;anchors.rightMargin:3;anchors.verticalCenter:parent.verticalCenter}
            ColumnLayout{
                anchors.fill:parent;anchors.margins:12;anchors.rightMargin:67
                RowLayout{
                    Label{text:modelData.kind;color:Theme.accent;font.bold:true}
                    Label{text:modelData.title+"  "+modelData.day;Layout.fillWidth:true;textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary}
                    Label{text:modelData.stamp;color:Theme.hint;font.pixelSize:11}
                }
                Label{text:modelData.excerpt;maximumLineCount:1;Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.ink}
            }
            TapHandler{onTapped:if(!versionRail.moving&&!versionRail.reveal){root.item=modelData;preview.text=backend.tools.versionText(modelData.uid);root.feedback=""}}
        }
    }
    ScrollView{id:entryScroll;
        visible:!!root.item;clip:true;Layout.fillHeight:true;Layout.fillWidth:true
        RecordArea{viewport:entryScroll.contentItem;id:preview;readOnly:true;selectByMouse:true;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;color:Theme.ink;padding:14
            background:Rectangle{color:Theme.paper;radius:16}}
    }
    RowLayout{
        visible:!!root.item
        GlassButton{text:"返回";onClicked:root.item=null}
        Item{Layout.fillWidth:true}
        GlassButton{text:"永久删除";onClicked:remove.open()}
        GlassButton{text:"恢复副本";accent:true;onClicked:{
            if(backend.tools.recover(root.item.uid))root.refresh()
            else root.feedback="无法恢复，请刷新后重试"
        }}
    }
    Label{visible:!!text;text:root.feedback;color:Theme.warning}
    GlassDialog{id:remove;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"永久删除这一条本机历史？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:if(root.item && backend.tools.purgeVersion(root.item.uid))root.refresh();else root.feedback="删除失败"}
}
