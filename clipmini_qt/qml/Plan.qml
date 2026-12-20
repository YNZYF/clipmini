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
    property bool calendarMode:false
    property string taskKey:""
    property string page
    property var rows:visible?backend.tasks:[]
    signal edit(var row)
    onAboutToShow:{page=backend.pageId;day=backend.dateOffset(0)}
    onClosed:{moving="";picker.close()}
    Connections{target:backend;function onChanged(){if(plan.visible && plan.page!==backend.pageId)plan.close()}}
    function lane(t){
        return t.completed?2:(!t.due || t.due>backend.dateOffset(0))?1:0
    }
    background:Rectangle{radius:22;color:Theme.sheet;border.color:Theme.stroke}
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
            GlassButton{text:"‹";onClicked:plan.day=backend.tools.offsetDay(plan.day,-1)}
            GlassButton{text:plan.day;onClicked:{plan.taskKey="";picker.open()}}
            GlassButton{text:"›";onClicked:plan.day=backend.tools.offsetDay(plan.day,1)}
            GlassButton{text:"今天";onClicked:plan.day=backend.dateOffset(0)}
        }
        RowLayout{
            visible:plan.calendarMode;Layout.fillWidth:true
            Repeater{
                model:plan.calendarMode && !!plan.day?7:0
                GlassButton{
                    required property int index
                    property string dateKey:backend.tools.offsetDay(plan.day,index-3)
                    Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:54;padding:2
                    accent:index===3
                    text:dateKey.slice(-2)+"\n"+plan.rows.filter(t=>t.due===dateKey).length+"项"
                    onClicked:plan.day=dateKey
                }
            }
        }
        Label{visible:!plan.calendarMode;color:Theme.secondary;text:"拖动 ⠿ 调整列内顺序，点日期调整排期";font.pixelSize:12}
        ListView{
            id:lanes;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:8
            orientation:ListView.Horizontal;snapMode:ListView.SnapToItem
            model:plan.calendarMode?1:3
            delegate:Rectangle{
                required property int index
                id:laneBox
                width:plan.calendarMode?lanes.width:Math.max(212,(lanes.width-16)/3)
                height:lanes.height;radius:18;color:Theme.field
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
                            z:grip.pressed?10:1
                            ColumnLayout{
                                anchors.fill:parent;anchors.margins:7;spacing:2
                                RowLayout{
                                    CheckBox{checked:!!card.modelData.completed;onClicked:backend.toggleTask(card.modelData.id)}
                                    Label{
                                        text:card.modelData.text;textFormat:Text.PlainText;Layout.fillWidth:true;maximumLineCount:2
                                        wrapMode:Text.Wrap;elide:Text.ElideRight;color:Theme.ink;font.strikeout:!!card.modelData.completed
                                        TapHandler{onTapped:{let row=card.modelData;plan.close();plan.edit(row)}}
                                    }
                                    Label{
                                        visible:!plan.calendarMode;text:"⠿";font.pixelSize:20;color:Theme.secondary;padding:5
                                        MouseArea{
                                            id:grip;objectName:"planGrip"+card.modelData.id;anchors.fill:parent;preventStealing:true;cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                                            property real first
                                            onPressed:event=>{first=mapToItem(cards.contentItem,event.x,event.y).y;plan.moving=card.modelData.id}
                                            onPositionChanged:event=>{
                                                let y=mapToItem(cards.contentItem,event.x,event.y).y
                                                card.y+=y-first;first=y
                                            }
                                            onCanceled:{cards.forceLayout();card.y=cards.model.findIndex(t=>t.id===plan.moving)*117;plan.moving=""}
                                            onReleased:{
                                                let from=cards.model.findIndex(t=>t.id===plan.moving)
                                                let to=Math.max(0,Math.min(cards.count-1,Math.round(card.y/117)))
                                                card.y=from*117
                                                let src=plan.moving;plan.moving=""
                                                if(from>=0 && from!==to)backend.tools.reorderTask(src,cards.model[to].id)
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
