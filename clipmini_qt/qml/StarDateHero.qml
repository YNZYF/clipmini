import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Decorative date-star motif, not a chart of actual astronomical positions.
Rectangle {
    id:hero
    objectName:"reviewStarDateHero"
    required property string day
    required property var dayInfo
    Layout.fillWidth:true;Layout.preferredHeight:82;radius:16
    gradient:Gradient{
        GradientStop{position:0;color:Theme.dark?"#26314e":"#e7e6fa"}
        GradientStop{position:1;color:Theme.dark?"#4c3b66":"#cfe5fa"}
    }
    border.color:Theme.dark?"#766294":"#d1c9eb";clip:true
    readonly property var stars:hero.day?backend.tools.reviewZodiac(hero.day,""):({})
    RowLayout{
        anchors.fill:parent;anchors.margins:10;spacing:10
        Label{objectName:"reviewSelectedDate";text:hero.day?String(Number(hero.day.slice(8,10))).padStart(2,"0"):"";Accessible.name:hero.day?Number(hero.day.slice(5,7))+"月"+Number(hero.day.slice(8,10))+"日":"";font.pixelSize:hero.width<320?43:51;font.weight:Font.Light;color:Theme.dark?"#f3e8ff":"#47448b"}
        ColumnLayout{
            Layout.fillWidth:true;spacing:3
            Label{Layout.fillWidth:true;text:hero.day?Number(hero.day.slice(0,4))+"年 "+Number(hero.day.slice(5,7))+"月 · "+(hero.dayInfo.weekday||""):"";font.pixelSize:13;font.weight:Font.DemiBold;color:Theme.dark?"#e6ddff":"#55508b";elide:Text.ElideRight}
            Label{Layout.fillWidth:true;text:hero.dayInfo.lunar||"";color:Theme.dark?"#d7cdef":"#655b8c";font.pixelSize:11;elide:Text.ElideRight}
            Label{Layout.fillWidth:true;text:[hero.stars.season,hero.dayInfo.festival||hero.dayInfo.term||"",hero.dayInfo.mark==="休"?"休假":hero.dayInfo.mark==="班"?"调休上班":""].filter(Boolean).join(" · ");font.pixelSize:12;color:Theme.dark?"#f6cd96":"#6b4692";elide:Text.ElideRight}
        }
        Item{
            visible:hero.width>=280;Layout.preferredWidth:65;Layout.preferredHeight:65
            Rectangle{anchors.centerIn:parent;width:57;height:57;radius:29;color:"transparent";border.color:Theme.dark?"#9286bf":"#ada3d8";border.width:1}
            Rectangle{anchors.centerIn:parent;width:44;height:44;radius:22;color:"transparent";border.color:Theme.dark?"#63558d":"#bbbcde";border.width:1}
            Label{anchors.centerIn:parent;text:(hero.stars.symbol||"✦")+"︎";font.family:Qt.platform.os==="windows"?"Segoe UI Symbol":"DejaVu Sans";font.pixelSize:31;color:Theme.dark?"#d8c7ff":"#6a4b9b"}
            Repeater{model:[{x:6,y:17},{x:48,y:5},{x:55,y:50},{x:17,y:55}]
                Label{required property var modelData;x:modelData.x;y:modelData.y;text:"✦";font.pixelSize:10;color:Theme.dark?"#f5d8a1":"#9b77b7"}
            }
        }
    }
}
