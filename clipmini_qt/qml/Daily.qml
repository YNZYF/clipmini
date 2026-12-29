import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout{
    id:review;spacing:10
    property var localOrder:[]
    function saveOrder(keys){
        if(backend.tools.storePlacement("daily-order:"+day,keys.length?{order:keys}:{}))localOrder=keys
    }
    function placement(){
        return {title:"每日回顾",scope:"review:"+day,rows:timeline.model.map(t=>({uid:t.key,title:t.title,kind:[t.clock,t.kind].filter(Boolean).join(" · ")}))}
    }
    function openPlaced(uid){
        let row=entries.find(t=>t.key===uid)
        if(row)jump(row.kind==="记录"?"记录":"待办",uid)
    }
    property string category:""
    property string day:""
    property var entries:[]
    signal summary(string value)
    function material(){return backend.tools.material(day)}
    signal jump(string kind,string key)
    function refresh(){if(visible && day)entries=backend.tools.timeline(day)}
    onDayChanged:{localOrder=backend.tools.readPlacement("daily-order:"+day).order||[];category="";refresh()}
    onVisibleChanged:{
        if(visible){if(!day)day=backend.dateOffset(0);else refresh()}
        else entries=[]
    }
    Connections{target:backend;function onChanged(){review.refresh()}}
    CalendarPanel{id:dates;onSelected:value=>review.day=value}
    RowLayout{
        GlassButton{text:"‹";onClicked:review.day=backend.tools.offsetDay(review.day,-1)}
        GlassButton{text:review.day;onClicked:{dates.open();dates.day=review.day;dates.cells=backend.tools.calendar(review.day)}}
        GlassButton{text:"›";onClicked:review.day=backend.tools.offsetDay(review.day,1)}
        GlassButton{text:"今天";onClicked:review.day=backend.dateOffset(0)}
        Item{Layout.fillWidth:true}
ActionShelf{label:"回顾操作"
        GlassButton{visible:review.localOrder.length>0;text:"恢复时间顺序";onClicked:review.saveOrder([])}
        GlassButton{quiet:true;text:"AI 日报";enabled:review.entries.length>0 && !backend.assistant.panelOpen;onClicked:review.summary(review.material())}
        GlassButton{text:"复制回顾";enabled:review.entries.length>0;onClicked:{
            backend.copyClip(review.material())
            backend.tools.message("已复制当天回顾")
        }}
}
    }
    RowLayout{
        spacing:8
        Repeater{
            model:["记录","待办","已完成"]
            AbstractButton{
                id:metric
                required property string modelData
                Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:66
                property bool chosen:review.category===modelData
                property color tone:modelData==="已完成"?Theme.success:modelData==="待办"?Theme.warning:Theme.accent
                text:modelData==="待办"?"到期未完成":modelData
                Accessible.name:text+"，点击筛选，再次点击查看全部"
                hoverEnabled:true
                onClicked:review.category=chosen?"":modelData
                background:Rectangle{radius:14;color:metric.chosen?Theme.highlight:metric.hovered?Theme.hover:Theme.card;border.color:metric.chosen||metric.visualFocus?metric.tone:Theme.stroke}
                contentItem:RowLayout{
                    spacing:7
                    Label{Layout.leftMargin:13;text:review.entries.filter(e=>e.kind===metric.modelData).length;font.pixelSize:23;font.weight:Font.DemiBold;color:metric.tone}
                    Label{Layout.fillWidth:true;text:metric.text;font.pixelSize:13;color:Theme.secondary;elide:Text.ElideRight}
                }
            }
        }
    }
    Rectangle{
        Layout.fillWidth:true;Layout.fillHeight:true;radius:16;color:Theme.card
        ListView{
            id:timeline;objectName:"dayEntries";anchors.fill:parent;anchors.margins:8;clip:true
            property var orderBoard:HoldOrder{host:timeline}
            model:{
                let a=review.category?review.entries.filter(e=>e.kind===review.category):review.entries.slice()
                if(!review.localOrder.length)return a
                let rank=new Map(review.localOrder.map((k,i)=>[k,i]))
                return a.sort((x,y)=>(rank.get(x.key)??99999)-(rank.get(y.key)??99999))
            }
            onModelChanged:positionViewAtBeginning()
            ScrollBar.vertical:ScrollBar{}
            Label{visible:!timeline.count;anchors.centerIn:parent;text:review.category?"当天没有这类内容":"当天没有记录或待办";color:Theme.secondary}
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
                width:ListView.view.width-8;height:Math.max(78,body.implicitHeight+26)
                radius:12;color:hover.hovered?Theme.hoverTint:"transparent"
                readonly property color tone:modelData.kind==="已完成"?Theme.success:modelData.kind==="待办"?Theme.warning:Theme.accent
                MoveGrip{id:dayMove;rail:dayRail;objectName:"dailyMove"+eventRow.index;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter}
                ActionGrip{rail:dayRail;objectName:"dailyActionGrip"+eventRow.index;anchors.right:dayMove.left;anchors.rightMargin:3;anchors.verticalCenter:parent.verticalCenter}
                HoverHandler{id:hover;cursorShape:Qt.PointingHandCursor}
                Label{x:9;y:15;text:eventRow.modelData.clock||"—";font.pixelSize:13;color:Theme.secondary}
                Rectangle{x:66;y:eventRow.index===0?23:0;width:1;height:(eventRow.index===timeline.count-1?23:parent.height)-y;color:Theme.divider}
                Rectangle{x:62;y:19;width:9;height:9;radius:5;color:eventRow.tone}
                ColumnLayout{
                    id:body;x:86;y:12;width:Math.max(30,parent.width-155);spacing:5
                    RowLayout{
                        Label{text:eventRow.modelData.kind;font.pixelSize:12;font.weight:Font.DemiBold;color:eventRow.tone}
                        Label{Layout.fillWidth:true;text:eventRow.modelData.page||"";elide:Text.ElideRight;textFormat:Text.PlainText;font.pixelSize:12;color:Theme.secondary}
                    }
                    Label{Layout.fillWidth:true;text:eventRow.modelData.title;textFormat:Text.PlainText;wrapMode:Text.Wrap;maximumLineCount:4;elide:Text.ElideRight;font.pixelSize:15;lineHeight:1.2;color:Theme.ink}
                }
                TapHandler{onTapped:if(!dayRail.moving&&!dayRail.reveal)review.jump(eventRow.modelData.kind==="记录"?"记录":"待办",eventRow.modelData.key)}
            }
        }
    }
}
