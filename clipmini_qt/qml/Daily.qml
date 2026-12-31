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
    property string detailDate:""
    property int detailRevision:-1
    readonly property var selectedCell:cells.find(c=>c.day===day)||({})
    property bool revealRequested:false
    property bool monthOnly:false
    // Keep the already-built, invisible scene only during short page hopping.
    // An idle visit releases the views and the local projection.
    property bool keepViews:false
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
    LazySurface{id:reports;owner:review;factory:Component{WorkReport{}}}
    function openReport(){reports.call("openDay",day||backend.dateOffset(0))}

    function syncDetail(){
        if(!visible||!detailsOpen||!day)return
        const revision=backend.tools.reviewRevision()
        if(detailDate===day&&detailRevision===revision)return
        detailInfo=backend.tools.reviewDay(day)
        detailDate=day;detailRevision=revision
    }
    function clearDetail(){
        detailTimer.stop();detailInfo=({entries:[]});detailDate="";detailRevision=-1
    }
    function refresh(force,deferDetail=false) {
        if(!visible||!month)return
        let revision=backend.tools.reviewRevision()
        let now=backend.dateOffset(0)
        if(force||revision!==seenRevision||now!==todayKey){
            todayKey=now
            cells=backend.tools.reviewMonth(month)
            if(detailsOpen){
                if(deferDetail){
                    if(detailRevision!==revision){detailDate=""}
                    detailTimer.start()
                }else syncDetail()
            }
            seenRevision=revision
        }
    }
    function start(){
        if(!month){day=backend.dateOffset(0);month=day.slice(0,7)+"-01";zodiacChoice=backend.tools.readPlacement("review:zodiac-choice").sign||""}
        releaseTimer.stop();keepViews=true
        revealRequested=false;monthOnly=false;refresh(!cells.length,true)
    }
    // The wide default is a binding to actual layout width, not a timer
    // guessing when ColumnLayout has assigned the viewport's geometry.
    onDetailsOpenChanged:{
        if(detailsOpen&&day)detailTimer.start()
        else if(visible&&!detailsOpen)clearDetail()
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
        }else syncDetail()
    }
    function closeDetail(){monthOnly=true;revealRequested=false;clearDetail()}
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
        else if(keepViews){detailTimer.stop();releaseTimer.restart()}
    }
    Component.onCompleted:if(visible)start()
    Connections{target:backend;function onChanged(){review.refresh(false)}}
    Timer{id:detailTimer;interval:0;repeat:false;onTriggered:review.syncDetail()}
    Timer{id:releaseTimer;interval:4000;repeat:false;onTriggered:{
        if(review.visible)return
        review.keepViews=false;review.revealRequested=false;review.monthOnly=false
        review.cells=[];review.clearDetail();review.seenRevision=-1
        if(backend&&backend.tools)backend.tools.clearReview()
    }}
    Timer{interval:30000;repeat:true;running:review.visible;onTriggered:review.refresh(false)}
    RowLayout{
        anchors.fill:parent;spacing:10
        Loader{
            id:monthLoader;objectName:"reviewMonthLoader"
            property bool cached:false
            visible:review.visible&&(!review.detailsOpen||review.wide)
            active:visible||(review.keepViews&&cached)
            onLoaded:cached=true
            onActiveChanged:if(!active)cached=false
            Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0
            Layout.preferredWidth:review.detailsOpen&&review.wide?review.width*.51:review.width
            sourceComponent:Component{
                DailyMonth{
                    month:review.month;cells:review.cells;selectedDay:review.day
                    onNavigate:value=>review.changeMonth(value)
                    onToday:review.goToday()
                    onSelect:value=>review.openDate(value)
                    onReports:review.openReport()
                }
            }
        }
        Loader{
            id:detailLoader;objectName:"reviewDetailLoader"
            property bool cached:false
            visible:review.visible&&review.detailsOpen
            active:visible||(review.keepViews&&cached)
            onLoaded:cached=true
            onActiveChanged:if(!active)cached=false
            Layout.fillHeight:true;Layout.fillWidth:true;Layout.minimumWidth:0
            Layout.preferredWidth:review.wide?review.width*.49:review.width
            sourceComponent:Component{
                Flickable{
                    id:dayScroll;objectName:"reviewStarDayScroll"
                    readonly property alias dayPanel:dayDetail
                    clip:true;contentWidth:Math.max(1,width-(interactive?9:0));contentHeight:Math.max(height,width<380?620:560)
                    boundsBehavior:Flickable.StopAtBounds;interactive:contentHeight>height
                    ScrollBar.vertical:ScrollBar{policy:dayScroll.interactive?ScrollBar.AlwaysOn:ScrollBar.AlwaysOff}
                    onContentHeightChanged:if(contentY>Math.max(0,contentHeight-height))contentY=Math.max(0,contentHeight-height)
                    Connections{target:review;function onDayChanged(){dayScroll.contentY=0}}
                    GlassButton{
                        parent:dayScroll;objectName:"reviewStickyBack"
                        visible:dayScroll.interactive&&dayScroll.contentY>92
                        anchors.top:parent.top;anchors.left:parent.left;anchors.margins:4
                        z:5;text:"‹ 月历";implicitHeight:30
                        Accessible.name:"返回月历"
                        onClicked:review.closeDetail()
                    }
                    ColumnLayout{
                        width:dayScroll.contentWidth;height:dayScroll.contentHeight;spacing:7
                        StarDateHero{day:review.day;dayInfo:review.detailDate===review.day?review.detailInfo:review.selectedCell}
                        Item{
                            Layout.fillWidth:true;Layout.fillHeight:true
                            DailyDetail{
                                id:dayDetail;anchors.fill:parent
                                day:review.day;info:review.detailDate===review.day?review.detailInfo:({entries:[]});selectedSign:review.zodiacChoice
                                loading:review.detailDate!==review.day
                                spaciousInfo:dayScroll.interactive
                                showStars:review.starsFirst
                                onShowStarsChanged:review.starsFirst=showStars
                                onSignSelected:sign=>review.setZodiacChoice(sign)
                                onBackRequested:review.closeDetail()
                                onReports:review.openReport()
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
