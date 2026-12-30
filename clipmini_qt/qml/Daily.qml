import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id:review
    objectName:"monthlyReview"
    property string month:""
    property string day:""
    property string todayKey:""
    property int seenRevision:-1
    property var cells:[]
    property var detailInfo:({entries:[]})
    property bool detailsOpen:false
    readonly property bool wide:width>=920
    signal summary(string value)
    signal jump(string kind,string key)

    function refresh(force) {
        if(!visible||!month)return
        let revision=backend.tools.reviewRevision()
        let now=backend.dateOffset(0)
        if(force||revision!==seenRevision||now!==todayKey){
            todayKey=now
            cells=backend.tools.reviewMonth(month)
            if(detailsOpen)detailInfo=backend.tools.reviewDay(day)
            seenRevision=revision
        }
    }
    function start(){
        if(!month){day=backend.dateOffset(0);month=day.slice(0,7)+"-01"}
        refresh(true)
    }
    function changeMonth(value){
        if(!value||value===month)return
        month=value;day=value;detailsOpen=false;detailInfo=({entries:[]});refresh(true)
    }
    function goToday(){
        day=backend.dateOffset(0);month=day.slice(0,7)+"-01"
        detailsOpen=false;detailInfo=({entries:[]});refresh(true)
    }
    function openDate(value){
        day=value
        if(day.slice(0,7)!==month.slice(0,7)){
            month=day.slice(0,7)+"-01";refresh(true)
        }
        detailInfo=backend.tools.reviewDay(day)
        detailsOpen=true
    }
    function closeDetail(){detailsOpen=false;detailInfo=({entries:[]})}
    function placement(){
        if(detailLoader.item)return detailLoader.item.placement()
        // Keep the original free-layout entry for today's/last-selected actual
        // rows even while showing the month view.
        let d=backend.tools.reviewDay(day||backend.dateOffset(0))
        let order=backend.tools.readPlacement("daily-order:"+d.day).order||[]
        let rank=new Map(order.map((k,i)=>[k,i]))
        let rows=d.entries.slice().sort((a,b)=>(rank.get(a.key)??99999)-(rank.get(b.key)??99999))
        return {title:"每日回顾",scope:"review:"+d.day,rows:rows.map(t=>({uid:t.key,title:t.title,kind:[t.clock,t.kind].filter(Boolean).join(" · ")}))}
    }
    function openPlaced(uid){
        let row=backend.tools.reviewDay(day||backend.dateOffset(0)).entries.find(t=>t.key===uid)
        if(row)jump(row.kind==="记录"?"记录":"待办",uid)
    }
    onVisibleChanged:{
        if(visible)start()
        else {cells=[];detailInfo=({entries:[]});detailsOpen=false;seenRevision=-1;if(backend&&backend.tools)backend.tools.clearReview()}
    }
    Component.onCompleted:if(visible)start()
    Connections{target:backend;function onChanged(){review.refresh(false)}}
    Timer{interval:30000;repeat:true;running:review.visible;onTriggered:review.refresh(false)}
    RowLayout{
        anchors.fill:parent;spacing:10
        Loader{
            id:monthLoader;active:review.visible
            visible:!review.detailsOpen||review.wide
            Layout.fillWidth:true;Layout.fillHeight:true
            sourceComponent:Component{
                DailyMonth{
                    month:review.month;cells:review.cells;selectedDay:review.day
                    onNavigate:value=>review.changeMonth(value)
                    onToday:review.goToday()
                    onSelect:value=>review.openDate(value)
                }
            }
        }
        Loader{
            id:detailLoader;objectName:"reviewDetailLoader"
            visible:review.detailsOpen;active:visible
            Layout.fillHeight:true;Layout.fillWidth:!review.wide
            Layout.preferredWidth:review.wide?344:review.width
            sourceComponent:Component{
                DailyDetail{
                    day:review.day;info:review.detailInfo
                    onBackRequested:review.closeDetail()
                    onSummary:value=>review.summary(value)
                    onJump:(kind,key)=>review.jump(kind,key)
                }
            }
        }
    }
}
