import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout{
    id:review;objectName:"reviewDayDetail";spacing:7
    required property string day
    required property var info
    property var localOrder:[]
    property string category:""
    property bool showStars:false
    property bool loading:false
    property bool spaciousInfo:false
    property string selectedSign:""
    signal signSelected(string sign)
    readonly property var entries:info.entries||[]
    readonly property var totals:entries.reduce((a,e)=>{a[e.kind]=(a[e.kind]||0)+1;return a},{})
    signal summary(string value)
    signal jump(string kind,string key)
    signal backRequested()
    signal reports()
    function saveOrder(keys){
        if(backend.tools.storePlacement("daily-order:"+day,keys.length?{order:keys}:{}))localOrder=keys
    }
    function placement(){
        return {title:"今时今日",scope:"review:"+day,rows:timeline.model.map(t=>({uid:t.key,title:t.title,kind:[t.clock,t.kind].filter(Boolean).join(" · ")}))}
    }
    function material(){return backend.tools.reviewMaterial(day)}
    function restoreOrder(){
        if(day&&backend&&backend.tools)localOrder=backend.tools.readPlacement("daily-order:"+day).order||[]
        category=""
    }
    onDayChanged:restoreOrder()
    Component.onCompleted:restoreOrder()
    RowLayout{
        Layout.fillWidth:true;spacing:6
        GlassButton{objectName:"reviewBackToMonth";text:"‹ 月历";quiet:true;implicitHeight:33;onClicked:review.backRequested()}
        Item{Layout.fillWidth:true}
        GlassButton{objectName:"dayReport";text:"报表";implicitHeight:30;onClicked:review.reports()}
        ActionShelf{label:"回顾操作"
            GlassButton{visible:review.localOrder.length>0;text:"恢复时间顺序";onClicked:review.saveOrder([])}
            GlassButton{quiet:true;text:"AI 日报";enabled:review.entries.length>0&&!backend.assistant.panelOpen;onClicked:review.summary(review.material())}
            GlassButton{objectName:"reviewCopyDay";text:"复制回顾";enabled:review.entries.length>0;onClicked:{
                backend.copyClip(review.material());backend.tools.message("已复制当天回顾")
            }}
        }
    }
    RowLayout{
        Layout.fillWidth:true;spacing:4
        GlassButton{objectName:"reviewShowAlmanac";text:"农历 · 黄历";quiet:review.showStars;accent:!review.showStars;implicitHeight:28;Layout.fillWidth:true;onClicked:review.showStars=false}
        GlassButton{objectName:"reviewShowStars";text:"✦ 星座解读";quiet:!review.showStars;accent:review.showStars;implicitHeight:28;Layout.fillWidth:true;onClicked:review.showStars=true}
    }
    SheetSurface{
        Layout.fillWidth:true;radius:12
        Layout.preferredHeight:Math.max(90,Math.min(270,(review.showStars?starScroll.contentHeight:almanac.contentHeight)+14))
        Layout.maximumHeight:review.spaciousInfo?270:Math.max(92,review.height*.44)
        Flickable{
            id:almanac;objectName:"reviewAlmanacScroll";visible:!review.showStars
            anchors.fill:parent;anchors.margins:7;clip:true
            contentWidth:width;contentHeight:almanacBody.implicitHeight+4
            boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
            ColumnLayout{
                id:almanacBody;width:almanac.width;spacing:5
                Label{
                    objectName:"reviewLunar";Layout.fillWidth:true;text:review.loading?"正在读取当天农历":review.info.hasLunar?review.info.lunar:"该日期农历资料未收录"
                    font.pixelSize:15;font.weight:Font.DemiBold;color:Theme.ink;wrapMode:Text.Wrap
                }
                Label{
                    objectName:"reviewFestival";Layout.fillWidth:true;visible:!!(review.info.festival||review.info.term||review.info.mark||!review.info.holidayKnown)
                    text:[review.info.festival,review.info.term,review.info.mark?(review.info.mark==="休"?"休假":"调休上班")+(review.info.holidayName&&!review.info.festival?.split(" · ").includes(review.info.holidayName)?" · "+review.info.holidayName:""):(!review.info.holidayKnown?"该年放假调休通知未收录":"")].filter(Boolean).join("  ·  ")
                    font.pixelSize:11;color:Theme.warning;wrapMode:Text.Wrap
                }
                Label{Layout.fillWidth:true;text:"黄历宜忌 · 传统文化参考";font.pixelSize:11;color:Theme.secondary}
                RowLayout{
                    Layout.fillWidth:true;spacing:7;visible:review.info.hasLunar===true
                    Rectangle{Layout.preferredWidth:27;Layout.preferredHeight:27;Layout.alignment:Qt.AlignTop
                        radius:7;color:Theme.dark?"#285b54":"#d9f0e8"
                        Label{anchors.centerIn:parent;text:"宜";font.pixelSize:14;font.bold:true;color:Theme.dark?"#8fe2ca":"#16765e"}
                    }
                    Label{objectName:"reviewYi";Layout.fillWidth:true;text:review.info.yi||"无特别记载";wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.ink;textFormat:Text.PlainText}
                }
                RowLayout{
                    Layout.fillWidth:true;spacing:7;visible:review.info.hasLunar===true
                    Rectangle{Layout.preferredWidth:27;Layout.preferredHeight:27;Layout.alignment:Qt.AlignTop
                        radius:7;color:Theme.dark?"#643e45":"#f6e1e4"
                        Label{anchors.centerIn:parent;text:"忌";font.pixelSize:14;font.bold:true;color:Theme.dark?"#ffb9bc":"#a13849"}
                    }
                    Label{objectName:"reviewJi";Layout.fillWidth:true;text:review.info.ji||"无特别记载";wrapMode:Text.Wrap;font.pixelSize:12;color:Theme.ink;textFormat:Text.PlainText}
                }
                Label{objectName:"reviewYiJiDisclaimer";text:"宜忌不作为科学、健康或投资建议";Layout.fillWidth:true;font.pixelSize:10;color:Theme.secondary;wrapMode:Text.Wrap}
            }
        }
        Flickable{
            id:starScroll;objectName:"reviewStarScroll";visible:review.showStars
            anchors.fill:parent;anchors.margins:8;clip:true;boundsBehavior:Flickable.StopAtBounds
            contentWidth:width;contentHeight:starLoader.item?starLoader.item.implicitHeight+4:0
            ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
            Loader{
                id:starLoader;width:starScroll.width;active:review.showStars
                sourceComponent:Component{
                    ZodiacPanel{
                        day:review.day;selectedSign:review.selectedSign;compact:width<400
                        onSignSelected:sign=>review.signSelected(sign)
                    }
                }
            }
        }
    }
    RowLayout{
        Layout.fillWidth:true;spacing:5
        Repeater{
            model:["记录","待办","已完成"]
            AbstractButton{
                id:metric
                required property string modelData
                Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:34
                property bool chosen:review.category===modelData
                property color tone:modelData==="已完成"?Theme.success:modelData==="待办"?Theme.warning:Theme.accent
                text:(review.totals[modelData]||0)+"  "+modelData
                Accessible.name:text+"，点击筛选，再次点击查看全部"
                hoverEnabled:true;onClicked:review.category=chosen?"":modelData
                background:Rectangle{radius:9;color:metric.chosen?Theme.highlight:metric.hovered?Theme.hover:Theme.card;border.color:metric.chosen||metric.visualFocus?metric.tone:Theme.stroke}
                contentItem:Label{horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;text:metric.text;color:metric.tone;font.pixelSize:12;font.weight:Font.DemiBold;elide:Text.ElideRight}
            }
        }
    }
    Rectangle{
        Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:70;radius:14;color:Theme.card
        ListView{
            id:timeline;objectName:"dayEntries";anchors.fill:parent;anchors.margins:8;clip:true
            property var orderBoard:HoldOrder{host:timeline}
            model:{
                if(!review.category&&!review.localOrder.length)return review.entries
                let a=review.category?review.entries.filter(e=>e.kind===review.category):review.entries.slice()
                if(!review.localOrder.length)return a
                let rank=new Map(review.localOrder.map((k,i)=>[k,i]))
                return a.sort((x,y)=>(rank.get(x.key)??99999)-(rank.get(y.key)??99999))
            }
            onModelChanged:positionViewAtBeginning()
            ScrollBar.vertical:ScrollBar{}
            Label{visible:!timeline.count;anchors.centerIn:parent;text:review.loading?"正在读取当天记录":review.category?"当天没有这类内容":"当天没有记录或待办";color:Theme.secondary}
            delegate:Rectangle{
                id:eventRow
                z:dayRail.moving?10:1
                transform:OrderShift{rail:dayRail}
                SwipeRail{
                    id:dayRail;anchors.fill:parent;tag:"review";orderBoard:timeline.orderBoard;rowIndex:eventRow.index
                    caption:eventRow.modelData.title;canPin:false;canDelete:false
                    tools:["打开","复制",eventRow.modelData.kind==="记录"?"转待办":"转记录","贴桌面","AI"]
                    onAction:label=>{
                        let r=eventRow.modelData
                        if(label==="打开")review.jump(r.kind==="记录"?"记录":"待办",r.key)
                        else if(label==="复制")backend.copyPlain(r.title)
                        else if(label==="AI")review.summary(r.title)
                        else if(label==="贴桌面"){let a=backend.tools.clipArea();backend.desktopPins.pinClip(r.title,"",a.cx,a.cy)}
                        else backend.tools.transfer(label==="转待办"?"tasks":"notes",r.title)
                    }
                    onDropped:i=>{
                        let keys=timeline.model.map(t=>t.key)
                        keys.splice(i,0,keys.splice(eventRow.index,1)[0])
                        let seen=new Set(keys),n=0
                        let rank=new Map(review.localOrder.map((k,j)=>[k,j]))
                        let all=review.entries.map(v=>v.key).sort((a,b)=>(rank.get(a)??99999)-(rank.get(b)??99999))
                        review.saveOrder(all.map(k=>seen.has(k)?keys[n++]:k))
                    }
                }
                required property var modelData
                required property int index
                width:ListView.view.width-8;height:Math.max(72,body.implicitHeight+24)
                radius:12;color:hover.hovered?Theme.hoverTint:"transparent"
                readonly property color tone:modelData.kind==="已完成"?Theme.success:modelData.kind==="待办"?Theme.warning:Theme.accent
                MoveGrip{rail:dayRail;objectName:"dailyActionGrip"+eventRow.index;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter}
                HoverHandler{id:hover;cursorShape:Qt.PointingHandCursor}
                Label{x:5;y:14;text:eventRow.modelData.clock||"—";font.pixelSize:11;color:Theme.secondary}
                Rectangle{x:47;y:eventRow.index===0?23:0;width:1;height:(eventRow.index===timeline.count-1?23:parent.height)-y;color:Theme.divider}
                Rectangle{x:43;y:19;width:9;height:9;radius:5;color:eventRow.tone}
                ColumnLayout{
                    id:body;x:61;y:10;width:Math.max(30,parent.width-98);spacing:4
                    RowLayout{
                        Label{text:eventRow.modelData.kind;font.pixelSize:12;font.weight:Font.DemiBold;color:eventRow.tone}
                        Label{Layout.fillWidth:true;text:[eventRow.modelData.page,eventRow.modelData.status].filter(Boolean).join(" · ");elide:Text.ElideRight;textFormat:Text.PlainText;font.pixelSize:12;color:Theme.secondary}
                    }
                    Label{Layout.fillWidth:true;text:eventRow.modelData.title;textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:6;elide:Text.ElideRight;font.pixelSize:14;lineHeight:1.2;color:Theme.ink}
                }
                TapHandler{onTapped:if(!dayRail.moving&&!dayRail.reveal)review.jump(eventRow.modelData.kind==="记录"?"记录":"待办",eventRow.modelData.key)}
            }
        }
    }
}
