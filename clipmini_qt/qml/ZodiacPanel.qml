import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Astrology-inspired journal prompts, explicitly not predictions. The user
// can choose a sign directly with no birth time, identity or connectivity.
ColumnLayout {
    id:stars
    required property string day
    property string selectedSign:""
    property bool compact:false
    signal signSelected(string sign)
    readonly property var reading:day?backend.tools.reviewZodiac(day,selectedSign):({})
    readonly property var choices:reading.choices||["日期对应星座"]
    spacing:6
    RowLayout {
        Layout.fillWidth:true;spacing:7
        Rectangle {
            Layout.preferredWidth:compact?38:45;Layout.preferredHeight:compact?38:45;radius:compact?12:14
            gradient:Gradient{
                GradientStop{position:0;color:Theme.dark?"#514e82":"#e9ddff"}
                GradientStop{position:1;color:Theme.dark?"#263456":"#d5e9ff"}
            }
            border.color:Theme.dark?"#8174b6":"#c8b5e7"
            Label{anchors.centerIn:parent;text:(stars.reading.symbol||"✦")+"︎";font.family:Qt.platform.os==="windows"?"Segoe UI Symbol":"DejaVu Sans";color:Theme.dark?"#d9c7ff":"#684ca0";font.pixelSize:25;font.weight:Font.DemiBold}
        }
        ColumnLayout{
            Layout.fillWidth:true;spacing:2
            Label{text:"星座 · 娱乐随笔";color:Theme.secondary;font.pixelSize:10}
            Label{objectName:"reviewZodiacTitle";text:stars.reading.sign||"";font.pixelSize:17;font.weight:Font.DemiBold;color:Theme.ink}
        }
        GlassChoice{
            objectName:"reviewZodiacChoice"
            readonly property bool menuOpen:popup.visible
            onVisibleChanged:if(!visible&&popup)popup.close()
            Layout.preferredWidth:Math.min(compact?125:153,Math.max(82,stars.width*.40));implicitHeight:31
            model:stars.choices
            currentIndex:Math.max(0,stars.choices.indexOf(stars.selectedSign))
            Accessible.name:"选择星座，不需要出生日期"
            onActivated:i=>stars.signSelected(i>0?stars.choices[i]:"")
        }
    }
    Label{
        objectName:"reviewZodiacSeason";Layout.fillWidth:true
        text:"所选日期对应 "+(stars.reading.season||"")+(stars.reading.season_range?" · "+stars.reading.season_range:"")+"（常见日期范围）"
        color:Theme.secondary;font.pixelSize:10;wrapMode:Text.Wrap
    }
    Label{objectName:"reviewZodiacHeadline";Layout.fillWidth:true;text:stars.reading.title||"";font.pixelSize:15;font.weight:Font.DemiBold;color:Theme.dark?"#d8c7ff":"#62438e";wrapMode:Text.Wrap}
    Label{objectName:"reviewZodiacText";Layout.fillWidth:true;text:stars.reading.text||"";font.pixelSize:12;lineHeight:1.22;wrapMode:Text.Wrap;color:Theme.ink}
    Rectangle{
        Layout.fillWidth:true;Layout.preferredHeight:question.implicitHeight+12;color:Theme.dark?"#423b64":"#f1eaff";radius:8
        Label{id:question;x:8;y:6;width:parent.width-16;text:"✦  "+(stars.reading.prompt||"");font.pixelSize:11;wrapMode:Text.Wrap;color:Theme.dark?"#ded0ff":"#64468f"}
    }
    Label{Layout.fillWidth:true;text:stars.reading.disclaimer||"";font.pixelSize:10;wrapMode:Text.Wrap;color:Theme.secondary}
}
