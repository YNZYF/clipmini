import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id:plan
    objectName:"planner"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true;padding:12
    width:Math.min(960,parent.width-20);height:Math.min(620,parent.height-22)
    property string day:""
    property string moving:""
    property string movingTitle:""
    property int destination:-1
    property int origin:-1
    property point pointer
    function updateTarget(){
        destination=pointer.x<0 || pointer.y<0 || pointer.x>=lanes.width || pointer.y>=lanes.height?-1:
            lanes.indexAt(pointer.x+lanes.contentX,pointer.y)
    }
    Timer{
        interval:32;repeat:true;running:!!plan.moving && lanes.contentWidth>lanes.width && (plan.pointer.x<25||plan.pointer.x>lanes.width-25)
        onTriggered:{
            let x=plan.pointer.x
            if(x<0 || x>lanes.width)return
            lanes.contentX=Math.max(0,Math.min(lanes.contentWidth-lanes.width,lanes.contentX+(x<25?-12:x>lanes.width-25?12:0)))
            plan.updateTarget()
        }
    }
    property bool calendarMode:false
    property bool month:false
    property string dropDay:""
    property var datesList:calendarMode && visible && day?backend.tools.dateGrid(day,month,0):[]
    property var counts:{
        let totals={}
        if(calendarMode)for(let t of rows)totals[t.due]=(totals[t.due]||0)+1
        return totals
    }
    function reschedule(key,target){
        dropDay=""
        if(target && target!==day && backend.tools.moveDue(key,target))day=target
    }
    function step(direction){
        day=month?backend.tools.dateGrid(day,true,direction).find(s=>s.endsWith("-01")):backend.tools.offsetDay(day,7*direction)
    }
    property string taskKey:""
    property string page
    property var rows:visible?backend.tasks:[]
    signal edit(var row)
    onAboutToShow:{page=backend.pageId;day=backend.dateOffset(0)}
    onClosed:{dropDay="";moving="";picker.close()}
    Connections{target:backend;function onChanged(){if(plan.visible && plan.page!==backend.pageId)plan.close()}}
    function lane(t){
        return t.completed?2:(!t.due || t.due>backend.dateOffset(0))?1:0
    }
    Label{
        parent:plan.contentItem;z:10
        visible:!!plan.moving && plan.destination>=0 && plan.destination!==plan.origin
        x:Math.max(0,Math.min(plan.availableWidth-width,plan.pointer.x-width/2))
        y:Math.max(0,Math.min(plan.availableHeight-height,lanes.y+plan.pointer.y-16))
        text:plan.movingTitle;textFormat:Text.PlainText;elide:Text.ElideRight;maximumLineCount:1
        width:Math.min(188,plan.availableWidth);padding:10;color:"white"
        background:Rectangle{radius:14;color:Theme.selected}
    }
    background:SheetSurface{}
    CalendarPanel{id:picker;onSelected:value=>{
        if(plan.taskKey)backend.tools.moveDue(plan.taskKey,value)
        else plan.day=value
    }}
    ColumnLayout{
        anchors.fill:parent;spacing:9
        RowLayout{
            GlassButton{text:"看板";accent:!plan.calendarMode;onClicked:plan.calendarMode=false}
            GlassButton{text:"日历";accent:plan.calendarMode;onClicked:plan.calendarMode=true}
            Item{Layout.fillWidth:true}
            GlassButton{text:"撤回";onClicked:backend.undoAction()}
            GlassButton{text:"关闭";onClicked:plan.close()}
        }
        RowLayout{
            visible:plan.calendarMode
            GlassButton{text:"‹";onClicked:plan.step(-1)}
            GlassButton{text:plan.day;onClicked:{plan.taskKey="";picker.open()}}
            GlassButton{text:"›";onClicked:plan.step(1)}
            GlassButton{text:"今天";onClicked:plan.day=backend.dateOffset(0)}
            Item{Layout.fillWidth:true}
            GlassButton{text:"周";accent:!plan.month;onClicked:plan.month=false}
            GlassButton{text:"月";accent:plan.month;onClicked:plan.month=true}
        }
        Grid{
            id:dates;objectName:"scheduleGrid";columns:7;spacing:3
            visible:plan.calendarMode;Layout.fillWidth:true
            property real cell:Math.max(1,(plan.availableWidth-18)/7)
            property int line:plan.month?34:48
            function hit(pos){
                if(pos.x<0 || pos.x>=width || pos.y<22 || pos.y>=height)return ""
                return plan.datesList[Math.floor((pos.y-22)/(line+3))*7+Math.floor(pos.x/(cell+3))]||""
            }
            Repeater{
                model:["一","二","三","四","五","六","日"]
                Label{required property string modelData;width:dates.cell;height:19;text:modelData;horizontalAlignment:Text.AlignHCenter;color:Theme.secondary}
            }
            Repeater{
                model:plan.datesList
                Rectangle{
                    required property string modelData
                    objectName:"due"+modelData
                    width:dates.cell;height:dates.line;radius:11
                    property int count:plan.counts[modelData]||0
                    property bool selected:plan.dropDay?plan.dropDay===modelData:plan.day===modelData
                    color:selected?Theme.selected:Theme.card
                    border.color:modelData===backend.dateOffset(0)?Theme.ring:Theme.stroke
                    opacity:!plan.month || modelData.slice(0,7)===plan.day.slice(0,7) || selected?1:.55
                    Label{anchors.centerIn:parent;color:parent.selected?"white":Theme.ink;font.pixelSize:12
                        text:parent.modelData.slice(-2)+(parent.count?(plan.month?" · ":"\n")+parent.count+"项":"")}
                    TapHandler{onTapped:plan.day=parent.modelData}
                }
            }
        }
        Label{visible:plan.calendarMode;color:Theme.secondary;font.pixelSize:12;text:plan.dropDay?"松开改到 "+plan.dropDay:"单击六点编辑 · 长按六点拖到日期改期，保留提醒时间"}
        Label{visible:!plan.calendarMode;color:Theme.secondary;text:plan.moving && plan.destination!==plan.origin && plan.destination>=0?["松开排到今天","松开排到明天或保留未来日期","松开标记完成"][plan.destination]:"单击六点编辑 · 长按拖动排序或跨列 · 点日期改期";font.pixelSize:12}
        ListView{
            id:lanes;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:8
            cacheBuffer:2000;orientation:ListView.Horizontal;snapMode:ListView.SnapToItem
            model:plan.calendarMode?1:3
            delegate:Rectangle{
                required property int index
                id:laneBox
                width:plan.calendarMode?lanes.width:Math.max(212,(lanes.width-16)/3)
                height:lanes.height;radius:18;color:Theme.field
                border.width:2;border.color:plan.moving && plan.destination===index?Theme.ring:"transparent"
                Behavior on border.color{enabled:Theme.motion;ColorAnimation{duration:Theme.feedback}}
                ColumnLayout{
                    anchors.fill:parent;anchors.margins:8
                    Label{
                        Layout.margins:5;font.bold:true;color:Theme.ink
                        text:(plan.calendarMode?"当日待办":["今天与逾期","以后与未排期","已完成"][laneBox.index])+"   "+cards.count
                    }
                    ListView{
                        id:cards;Layout.fillWidth:true;Layout.fillHeight:true;spacing:7;clip:true
                        model:plan.rows.filter(t=>plan.calendarMode?t.due===plan.day:plan.lane(t)===laneBox.index).sort((a,b)=>(a.position??1e9)-(b.position??1e9))
                        Label{anchors.centerIn:parent;visible:!cards.count;color:Theme.hint;text:"暂无事项"}
                        delegate:Rectangle{
                            id:card;required property var modelData
                            width:cards.width;height:110;radius:14;color:Theme.card;border.color:grip.pressed?Theme.ring:Theme.stroke
                            z:grip.held?10:1
                            ColumnLayout{
                                anchors.fill:parent;anchors.margins:7;spacing:2
                                RowLayout{
                                    ProgressRing{items:card.modelData.options.checklist||[]}
                                    GlassCheck{checked:!!card.modelData.completed;onClicked:backend.toggleTask(card.modelData.id)}
                                    Label{
                                        text:card.modelData.text;textFormat:Text.PlainText;Layout.fillWidth:true;maximumLineCount:2
                                        wrapMode:Text.Wrap;elide:Text.ElideRight;color:Theme.ink;font.strikeout:!!card.modelData.completed
                                        TapHandler{onTapped:{let row=card.modelData;plan.close();plan.edit(row)}}
                                    }
                                    Rectangle{
                                        id:handle;visible:!plan.calendarMode || !card.modelData.completed
                                        Layout.preferredWidth:28;Layout.preferredHeight:30;radius:8
                                        color:grip.held?Theme.highlight:grip.containsMouse?Theme.hoverTint:"transparent"
                                        Accessible.role:Accessible.Button;Accessible.name:"排期与排序"
                                        Accessible.description:"单击编辑，长按排序或拖到日期改期"
                                        Accessible.onPressAction:handle.edit()
                                        activeFocusOnTab:visible
                                        border.width:activeFocus?2:0;border.color:Theme.ring
                                        function edit(){let row=card.modelData;plan.close();plan.edit(row)}
                                        Keys.onReturnPressed:handle.edit()
                                        Keys.onSpacePressed:handle.edit()
                                        ToolTip.visible:grip.containsMouse&&!grip.pressed;ToolTip.delay:420;ToolTip.text:"单击编辑 · 长按拖动排序或改期"
                                        Grid{anchors.centerIn:parent;columns:2;rowSpacing:3;columnSpacing:3;Repeater{model:6;Rectangle{width:3;height:3;radius:1.5;color:grip.held||grip.containsMouse?Theme.accent:Theme.secondary}}}
                                        Timer{id:holdGrip;interval:340;onTriggered:if(grip.pressed&&!grip.cancelled)grip.begin()}
                                        MouseArea{
                                            id:grip;objectName:"planGrip"+card.modelData.id;anchors.fill:parent;preventStealing:true;hoverEnabled:true;cursorShape:held?Qt.ClosedHandCursor:Qt.PointingHandCursor
                                            property real first
                                            property point start
                                            property bool held:false
                                            property bool cancelled:false
                                            function begin(){
                                                held=true
                                                if(plan.calendarMode){plan.dropDay="";return}
                                                plan.movingTitle=card.modelData.text;plan.origin=plan.destination=laneBox.index
                                                plan.pointer=lanes.mapFromItem(null,start.x,start.y)
                                                first=cards.contentItem.mapFromItem(null,start.x,start.y).y;plan.moving=card.modelData.id
                                            }
                                            onPressed:event=>{start=mapToItem(null,event.x,event.y);held=false;cancelled=false;holdGrip.restart()}
                                            onPositionChanged:event=>{
                                                if(!pressed)return
                                                if(!held){let p=mapToItem(null,event.x,event.y);if(Math.hypot(p.x-start.x,p.y-start.y)>7){cancelled=true;holdGrip.stop()};return}
                                                if(plan.calendarMode){plan.dropDay=dates.hit(mapToItem(dates,event.x,event.y));return}
                                                plan.pointer=mapToItem(lanes,event.x,event.y);plan.updateTarget()
                                                let y=mapToItem(cards.contentItem,event.x,event.y).y
                                                card.y+=y-first;first=y
                                            }
                                            onCanceled:{holdGrip.stop();plan.dropDay="";if(held&&!plan.calendarMode){cards.forceLayout();card.y=cards.model.findIndex(t=>t.id===plan.moving)*117;plan.moving=""};held=false}
                                            onReleased:event=>{
                                                holdGrip.stop()
                                                if(!held){if(!cancelled&&containsMouse)handle.edit();return}
                                                held=false
                                                if(plan.calendarMode){let target=dates.hit(mapToItem(dates,event.x,event.y));plan.reschedule(card.modelData.id,target);return}
                                                let from=cards.model.findIndex(t=>t.id===plan.moving)
                                                let to=Math.max(0,Math.min(cards.count-1,Math.round(card.y/117)))
                                                card.y=from*117
                                                let src=plan.moving;plan.moving=""
                                                if(from<0 || plan.destination<0)return
                                                if(plan.destination!==plan.origin)backend.tools.moveLane(src,plan.destination)
                                                else if(from!==to)backend.tools.reorderTask(src,cards.model[to].id)
                                            }
                                        }
                                    }
                                }
                                GlassButton{
                                    Layout.fillWidth:true;implicitHeight:30;enabled:!card.modelData.completed
                                    text:(card.modelData.due||"选择日期")+"  "+card.modelData.clock
                                    onClicked:{plan.taskKey=card.modelData.id;picker.open()}
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
