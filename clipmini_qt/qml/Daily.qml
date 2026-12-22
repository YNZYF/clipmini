import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout{
    id:review
    property string day:""
    property var entries:[]
    signal summary(string value)
    function material(){return backend.tools.material(day)}
    signal jump(string kind,string key)
    function refresh(){if(visible && day)entries=backend.tools.timeline(day)}
    onDayChanged:refresh()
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
        GlassButton{text:"AI 日报";enabled:review.entries.length>0 && !backend.assistant.panelOpen;onClicked:review.summary(review.material())}
        GlassButton{text:"复制回顾";enabled:review.entries.length>0;onClicked:{
            backend.copyClip(review.material())
            backend.tools.message("已复制当天回顾")
        }}
    }
    RowLayout{
        Repeater{
            model:["记录","待办","已完成"]
            Rectangle{
                required property string modelData
                Layout.fillWidth:true;Layout.preferredWidth:1;implicitHeight:76;radius:19;color:Theme.card;border.color:Theme.stroke
                Column{
                    anchors.left:parent.left;anchors.leftMargin:15;anchors.verticalCenter:parent.verticalCenter
                    Label{font.bold:true;font.pixelSize:23;color:modelData==="已完成"?Theme.success:Theme.accent;text:review.entries.filter(e=>e.kind===modelData).length}
                    Label{text:modelData==="待办"?"当日到期未完成":modelData;color:Theme.secondary;font.pixelSize:12}
                }
            }
        }
    }
    ListView{
        objectName:"dayEntries";Layout.fillWidth:true;Layout.fillHeight:true;clip:true;model:review.entries
        Label{visible:!review.entries.length;anchors.centerIn:parent;text:"当天没有记录或待办";color:Theme.hint}
        delegate:Item{
            required property var modelData
            width:ListView.view.width;height:86
            Label{x:0;y:24;text:modelData.clock||"—";color:Theme.secondary}
            Rectangle{x:56;width:1;height:parent.height;color:Theme.hint;opacity:.3}
            Rectangle{
                x:49;y:24;width:15;height:15;radius:8;color:modelData.kind==="已完成"?Theme.selected:Theme.accent
                TickStroke{anchors.fill:parent;marked:modelData.kind==="已完成"}
            }
            Rectangle{
                x:74;width:parent.width-74;height:78;radius:17;color:"transparent"
                EntryRule{}
                HoverHandler{id:hover}
                ColumnLayout{
                    anchors.fill:parent;anchors.margins:11
                    Label{text:modelData.kind+"  ·  "+modelData.page;textFormat:Text.PlainText;Layout.fillWidth:true;elide:Text.ElideRight;font.pixelSize:12;color:Theme.secondary}
                    Label{text:modelData.title;font.strikeout:modelData.kind==="已完成";textFormat:Text.PlainText;Layout.fillWidth:true;elide:Text.ElideRight;maximumLineCount:2;wrapMode:Text.Wrap;color:Theme.ink}
                }
                TapHandler{onTapped:review.jump(modelData.kind==="记录"?"记录":"待办",modelData.key)}
            }
        }
    }
}
