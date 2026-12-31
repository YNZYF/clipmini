import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout{
    id:monthView
    onVisibleChanged:if(!visible&&jumpMonth)jumpMonth.close()
    objectName:"reviewMonthView"
    spacing:8
    required property string month
    required property var cells
    required property string selectedDay
    signal navigate(string value)
    signal today()
    signal select(string value)
    signal reports()
    readonly property color recordInk:Theme.dark?"#8fe2ca":"#16765e"
    readonly property color taskInk:Theme.dark?"#f8ca8b":"#9b541a"
    readonly property color recordBg:Theme.dark?"#285b54":"#d9f0e8"
    readonly property color taskBg:Theme.dark?"#674d30":"#f8e7cc"

    RowLayout{
        Layout.fillWidth:true;spacing:monthView.width<420?4:7
        ColumnLayout{
            Layout.fillWidth:true;spacing:0
            Label{
                text:"时序 · 月历";font.pixelSize:11;color:Theme.secondary
            }
            GlassButton{
                objectName:"reviewMonthJump"
                text:monthView.month?(Number(monthView.month.slice(0,4))+"年 "+Number(monthView.month.slice(5,7))+"月 ▾"):"月历"
                quiet:true;font.pixelSize:monthView.width<420?21:27;font.weight:Font.DemiBold
                implicitHeight:38;Layout.alignment:Qt.AlignLeft
                onClicked:jumpMonth.open()
                Accessible.name:"选择年份与月份"
            }
        }
        GlassButton{objectName:"reviewPreviousMonth";text:"‹";implicitWidth:33;implicitHeight:34;Accessible.name:"上个月";onClicked:monthView.navigate(backend.tools.reviewOffsetMonth(monthView.month,-1))}
        GlassButton{objectName:"reviewToday";text:"今天";implicitHeight:34;Accessible.name:"回到今天所在月份";onClicked:monthView.today()}
        GlassButton{objectName:"reviewNextMonth";text:"›";implicitWidth:33;implicitHeight:34;Accessible.name:"下个月";onClicked:monthView.navigate(backend.tools.reviewOffsetMonth(monthView.month,1))}
    }
    SheetSurface{
        Layout.fillWidth:true;Layout.fillHeight:true;radius:16
        ColumnLayout{
            anchors.fill:parent;anchors.margins:8;spacing:4
            RowLayout{
                Layout.fillWidth:true;spacing:4
                Repeater{
                    model:["一","二","三","四","五","六","日"]
                    Label{required property string modelData;required property int index
                        Layout.fillWidth:true;Layout.preferredWidth:1;horizontalAlignment:Text.AlignHCenter
                        text:modelData;font.pixelSize:12;font.weight:Font.DemiBold
                        color:index>4?Theme.warning:Theme.secondary
                    }
                }
            }
            Flickable{
                id:calendarScroll;objectName:"reviewCalendarScroll"
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                contentWidth:width;contentHeight:Math.max(height,6*62+5*4)
                boundsBehavior:Flickable.StopAtBounds
                ScrollBar.vertical:ScrollBar{policy:ScrollBar.AsNeeded}
                GridLayout{
                    id:daysGrid
                    width:calendarScroll.width;height:calendarScroll.contentHeight
                    columns:7;rowSpacing:4;columnSpacing:4
                    Repeater{
                        model:monthView.cells
                        AbstractButton{
                            id:cell
                            required property var modelData
                            readonly property bool chosen:monthView.selectedDay===modelData.day
                            objectName:"reviewDay-"+modelData.day
                            Layout.fillWidth:true;Layout.preferredWidth:1
                            Layout.fillHeight:true;Layout.preferredHeight:1;Layout.minimumHeight:62
                            hoverEnabled:true;padding:2
                            focusPolicy:Qt.StrongFocus
                            opacity:modelData.inMonth||chosen?1:.57
                            Accessible.name:modelData.day+" "+(modelData.caption||"")+" "+modelData.mark+"，记录 "+modelData.notes+" 条，待办 "+modelData.tasks+" 项"
                            onClicked:monthView.select(modelData.day)
                            background:Rectangle{
                                radius:7
                                color:cell.chosen?Theme.highlight:cell.hovered?Theme.hover:Theme.paper
                                border.width:cell.chosen||cell.visualFocus?1.5:1
                                border.color:cell.chosen||cell.visualFocus||cell.modelData.today?Theme.accent:Theme.stroke
                            }
                            contentItem:ColumnLayout{
                                id:inside
                                spacing:1
                                RowLayout{
                                    Layout.fillWidth:true;spacing:1
                                    Rectangle{
                                        Layout.preferredWidth:22;Layout.preferredHeight:22;radius:11
                                        color:cell.modelData.today?Theme.accent:"transparent"
                                        Label{anchors.centerIn:parent;text:cell.modelData.number;font.pixelSize:18;font.weight:Font.DemiBold
                                            color:cell.modelData.today?(Theme.dark?Theme.lapis:"white"):(cell.modelData.weekend&&cell.modelData.mark!=="班"?Theme.warning:Theme.ink)}
                                    }
                                    Item{Layout.fillWidth:true}
                                    Rectangle{
                                        visible:!!cell.modelData.mark
                                        Layout.preferredWidth:14;Layout.preferredHeight:14;radius:5
                                        color:cell.modelData.mark==="休"?monthView.recordBg:monthView.taskBg
                                        Label{anchors.centerIn:parent;text:cell.modelData.mark;font.pixelSize:10;font.weight:Font.DemiBold;color:cell.modelData.mark==="休"?monthView.recordInk:monthView.taskInk}
                                    }
                                }
                                Label{
                                    Layout.fillWidth:true;elide:Text.ElideRight;textFormat:Text.PlainText
                                    text:cell.modelData.caption||""
                                    font.pixelSize:11;color:cell.modelData.festival?Theme.warning:cell.modelData.term?Theme.accent:Theme.secondary
                                }
                                Item{Layout.fillHeight:true}
                                RowLayout{
                                    Layout.fillWidth:true;spacing:2;Layout.preferredHeight:13
                                    Rectangle{
                                        objectName:"reviewNoteMarker-"+cell.modelData.day
                                        visible:cell.modelData.notes>0
                                        Layout.fillWidth:true;Layout.preferredWidth:1;Layout.preferredHeight:13;radius:3
                                        color:monthView.recordBg
                                        Label{anchors.centerIn:parent;text:parent.width>=24?"记"+cell.modelData.notes:"记";font.pixelSize:9;font.bold:true;color:monthView.recordInk}
                                    }
                                    Rectangle{
                                        objectName:"reviewTaskMarker-"+cell.modelData.day
                                        visible:cell.modelData.tasks>0
                                        Layout.fillWidth:true;Layout.preferredWidth:1;Layout.preferredHeight:13;radius:3
                                        color:monthView.taskBg
                                        Label{anchors.centerIn:parent;text:parent.width>=24?"待"+cell.modelData.tasks:"待";font.pixelSize:9;font.bold:true;color:monthView.taskInk}
                                    }
                                }
                            }
                        }
                    }
                }
                onContentHeightChanged:if(contentY>Math.max(0,contentHeight-height))contentY=Math.max(0,contentHeight-height)
            }
            RowLayout{
                Layout.fillWidth:true;spacing:6
                Rectangle{Layout.preferredWidth:9;Layout.preferredHeight:9;radius:3;color:monthView.recordInk}
                Label{text:"记录";font.pixelSize:10;color:Theme.secondary}
                Rectangle{Layout.preferredWidth:9;Layout.preferredHeight:9;radius:3;color:monthView.taskInk}
                Label{text:"待办";font.pixelSize:10;color:Theme.secondary}
                Item{Layout.fillWidth:true}
                Label{text:"休 · 班";font.pixelSize:10;color:Theme.secondary}
                Label{text:"中国大陆";font.pixelSize:10;color:Theme.secondary}
                GlassButton{objectName:"monthReport";text:"报表";implicitHeight:26;onClicked:monthView.reports()}
            }
        }
    }
    Popup{
        id:jumpMonth;objectName:"reviewMonthPicker"
        parent:Overlay.overlay;anchors.centerIn:parent
        width:Math.min(310,parent.width-20);height:175;padding:14
        closePolicy:Popup.CloseOnEscape|Popup.CloseOnPressOutside
        onOpened:{yearField.value=Number(monthView.month.slice(0,4));monthField.value=Number(monthView.month.slice(5,7))}
        background:SheetSurface{}
        ColumnLayout{
            anchors.fill:parent;spacing:9
            Label{text:"前往月份";font.bold:true;font.pixelSize:17;color:Theme.ink}
            RowLayout{
                Layout.fillWidth:true
                SpinBox{id:yearField;objectName:"reviewYearField";from:1901;to:2100;editable:true;Layout.fillWidth:true}
                Label{text:"年";color:Theme.secondary}
                SpinBox{id:monthField;objectName:"reviewMonthField";from:1;to:12;editable:true;Layout.preferredWidth:100}
                Label{text:"月";color:Theme.secondary}
            }
            RowLayout{
                Layout.fillWidth:true;Item{Layout.fillWidth:true}
                GlassButton{text:"取消";onClicked:jumpMonth.close()}
                GlassButton{objectName:"reviewGoMonth";text:"前往";accent:true;onClicked:{

                    monthView.navigate(String(yearField.value)+"-"+String(monthField.value).padStart(2,"0")+"-01");jumpMonth.close()
                }}
            }
        }
    }
}
