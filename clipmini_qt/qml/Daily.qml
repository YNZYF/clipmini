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
    property bool revealRequested:false
    property bool monthOnly:false
    readonly property bool detailsOpen:visible&&(revealRequested||(wide&&!monthOnly))
    // The user selected 星笺: production has one layout, adaptive at smaller widths.
    property bool starsFirst:true
    property string zodiacChoice:""
    function setZodiacChoice(value){
        if(backend.tools.storePlacement("review:zodiac-choice",{sign:value}))zodiacChoice=value
    }
    readonly property bool wide:width>=780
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
        if(!month){day=backend.dateOffset(0);month=day.slice(0,7)+"-01";zodiacChoice=backend.tools.readPlacement("review:zodiac-choice").sign||""}
        revealRequested=false;monthOnly=false;refresh(true)
    }
    // The wide default is a binding to actual layout width, not a timer
    // guessing when ColumnLayout has assigned the viewport's geometry.
    onDetailsOpenChanged:{
        if(detailsOpen&&day)detailInfo=backend.tools.reviewDay(day)
        else if(!detailsOpen)detailInfo=({entries:[]})
    }
    function changeMonth(value){
        if(!value||value===month)return
        month=value;day=value;revealRequested=false;monthOnly=false;refresh(true)
    }
    function goToday(){
        day=backend.dateOffset(0);month=day.slice(0,7)+"-01"
        revealRequested=false;monthOnly=false;refresh(true)
    }
    function openDate(value){
        if(!value)return
        day=value;revealRequested=true;monthOnly=false
        if(day.slice(0,7)!==month.slice(0,7)){
            month=day.slice(0,7)+"-01";refresh(true)
        }else detailInfo=backend.tools.reviewDay(day)
    }
    function closeDetail(){monthOnly=true;revealRequested=false;detailInfo=({entries:[]})}
    function placement(){
        if(detailLoader.item&&detailLoader.item.dayPanel)return detailLoader.item.dayPanel.placement()
        // Keep the original free-layout entry for today's/last-selected actual
        // rows even while showing the month view.
        let d=backend.tools.reviewDay(day||backend.dateOffset(0))
        let order=backend.tools.readPlacement("daily-order:"+d.day).order||[]
        let rank=new Map(order.map((k,i)=>[k,i]))
        let rows=d.entries.slice().sort((a,b)=>(rank.get(a.key)??99999)-(rank.get(b.key)??99999))
        return {title:"今时今日",scope:"review:"+d.day,rows:rows.map(t=>({uid:t.key,title:t.title,kind:[t.clock,t.kind].filter(Boolean).join(" · ")}))}
    }
    function openPlaced(uid){
        let row=backend.tools.reviewDay(day||backend.dateOffset(0)).entries.find(t=>t.key===uid)
        if(row)jump(row.kind==="记录"?"记录":"待办",uid)
    }
    onVisibleChanged:{
        if(visible)start()
        else {revealRequested=false;monthOnly=false;cells=[];detailInfo=({entries:[]});seenRevision=-1;if(backend&&backend.tools)backend.tools.clearReview()}
    }
    Component.onCompleted:if(visible)start()
    Connections{target:backend;function onChanged(){review.refresh(false)}}
    Timer{interval:30000;repeat:true;running:review.visible;onTriggered:review.refresh(false)}
    RowLayout{
        anchors.fill:parent;spacing:10
        Loader{
            id:monthLoader;visible:review.visible&&(!review.detailsOpen||review.wide);active:visible
            Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0
            Layout.preferredWidth:review.detailsOpen&&review.wide?review.width*.51:review.width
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
            visible:review.visible&&review.detailsOpen;active:visible
            Layout.fillHeight:true;Layout.fillWidth:true;Layout.minimumWidth:0
            Layout.preferredWidth:review.wide?review.width*.49:review.width
            sourceComponent:Component{
                Flickable{
                    id:dayScroll;objectName:"reviewStarDayScroll"
                    readonly property alias dayPanel:dayDetail
                    clip:true;contentWidth:width;contentHeight:Math.max(height,430)
                    boundsBehavior:Flickable.StopAtBounds;interactive:contentHeight>height
                    ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
                    onContentHeightChanged:if(contentY>Math.max(0,contentHeight-height))contentY=Math.max(0,contentHeight-height)
                    ColumnLayout{
                        width:dayScroll.width;height:dayScroll.contentHeight;spacing:7
                        StarDateHero{day:review.day;dayInfo:review.detailInfo}
                        Item{
                            Layout.fillWidth:true;Layout.fillHeight:true
                            DailyDetail{
                                id:dayDetail;anchors.fill:parent
                                day:review.day;info:review.detailInfo;selectedSign:review.zodiacChoice
                                showStars:review.starsFirst
                                onShowStarsChanged:review.starsFirst=showStars
                                onSignSelected:sign=>review.setZodiacChoice(sign)
                                onBackRequested:review.closeDetail()
                                onSummary:value=>review.summary(value)
                                onJump:(kind,key)=>review.jump(kind,key)
                            }
                        }
                    }
                }
            }
        }
    }
}
