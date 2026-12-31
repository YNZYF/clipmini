import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Popup{
    id:panel
    objectName:"focusPanel"
    parent:Overlay.overlay;anchors.centerIn:parent;modal:true
    width:Math.min(412,parent.width-16);height:Math.min(556,parent.height-18);padding:13
    background:SheetSurface{}
    property var clock:backend.focusClock
    property var state:clock.state
    property var plan:clock.program
    property var summary:({})
    property var today:({})
    property int days:1
    property bool editing:false
    property string error:""
    readonly property string next:plan.stage.startsWith("ready_")?plan.stage.slice(6):"work"
    readonly property string stage:state.active?(state.rest?(plan.stage==="long"?"long":"short"):"work"):next
    readonly property color tint:stage==="work"?Theme.accent:Theme.success
    function refresh(){if(visible){summary=clock.stats(days);today=days===1?summary:clock.stats(1)}}
    // A closed popup must not rebuild a ComboBox model of every task.
    // Keep a single JS snapshot so delegate textAt() does not cross into
    // Python once per choice on each unrelated page selection.
    property var taskOptions:[{text:"自由专注",id:""}]
    function refreshTasks(selected){
        taskOptions=[{text:"自由专注",id:""}].concat(clock.choices)
        picker.currentIndex=Math.max(0,taskOptions.findIndex(t=>t.id===selected))
    }
    function begin(key){
        refreshTasks(key||plan.link)
        editing=false;error="";open()
    }
    function result(ok){error=ok?"":"未能保存，请检查待办是否仍有效。";refresh()}
    function start(phase){result(clock.beginPhase(picker.currentValue||"",phase))}
    function options(){
        work.value=plan.work;shortRest.value=plan.short;longRest.value=plan.long;cycle.value=plan.cycle;goal.value=plan.goal
        autoRest.checked=plan.autoRest;autoWork.checked=plan.autoWork;editing=true
    }
    onOpened:refresh()
    onClosed:taskOptions=[{text:"自由专注",id:""}]
    onDaysChanged:refresh()
    Connections{target:panel.clock
        function onTasksChanged(){if(panel.visible)panel.refreshTasks(picker.currentValue||"")}
        function onProgramChanged(){panel.refresh()}
        function onChanged(){if(!panel.clock.state.active)panel.refresh()}
    }
    component Setting:RowLayout{
        property string label
        property alias value:input.value
        property alias limit:input.to
        Layout.fillWidth:true
        Label{text:parent.label;color:Theme.ink;Layout.fillWidth:true}
        SpinBox{id:input;from:1;editable:true;Layout.preferredWidth:116}
    }
    ColumnLayout{
        anchors.fill:parent;spacing:6
        RowLayout{
            Label{text:panel.editing?"计时设置":"番茄计时";font.bold:true;font.pixelSize:17;color:Theme.ink;Layout.fillWidth:true}
            GlassButton{quiet:true;text:panel.editing?"返回":"设置";onClicked:if(panel.editing)panel.editing=false;else panel.options()}
            GlassButton{quiet:true;text:"×";Accessible.name:"关闭";onClicked:panel.close()}
        }
        Label{visible:!!text;text:panel.error;color:Theme.warning;Layout.fillWidth:true;wrapMode:Text.Wrap}
        Flickable{
            id:scroller;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
            contentWidth:width;contentHeight:panel.editing?config.implicitHeight:dashboard.implicitHeight
            boundsBehavior:Flickable.StopAtBounds
            ScrollBar.vertical:ScrollBar{}
            Connections{target:panel;function onEditingChanged(){scroller.contentY=0}}
            ColumnLayout{
                id:config;width:parent.width-8;visible:panel.editing;spacing:9
                Setting{id:work;label:"专注（分钟）";limit:120}
                Setting{id:shortRest;label:"短休息（分钟）";limit:30}
                Setting{id:longRest;label:"长休息（分钟）";limit:60}
                Setting{id:cycle;label:"每几轮长休息";limit:12}
                Setting{id:goal;label:"每日目标（轮）";limit:32}
                GlassCheck{id:autoRest;text:"自动开始休息"}
                GlassCheck{id:autoWork;text:"休息结束后自动专注"}
                Label{Layout.fillWidth:true;wrapMode:Text.Wrap;text:"时长从下一阶段生效。提前结束只记录实际专注时间。";color:Theme.secondary;font.pixelSize:12}
                GlassButton{text:"保存设置";accent:true;Layout.fillWidth:true;onClicked:{
                    let ok=panel.clock.configure({work:work.value,short:shortRest.value,long:longRest.value,cycle:cycle.value,goal:goal.value,autoRest:autoRest.checked,autoWork:autoWork.checked})
                    panel.result(ok);if(ok)panel.editing=false
                }}
            }
            ColumnLayout{
                id:dashboard;width:parent.width-7;visible:!panel.editing;spacing:8
                GlassChoice{
                    id:picker;objectName:"focusTaskPicker";Layout.fillWidth:true;visible:!panel.state.active
                    model:panel.taskOptions;textRole:"text";valueRole:"id"
                }
                Label{visible:!!panel.state.active;Layout.fillWidth:true;text:panel.state.title||"";color:Theme.secondary;textFormat:Text.PlainText;elide:Text.ElideRight;horizontalAlignment:Text.AlignHCenter}
                Item{
                    Layout.alignment:Qt.AlignHCenter;implicitWidth:154;implicitHeight:154
                    Canvas{
                        anchors.fill:parent
                        property real portion:panel.state.active?panel.state.fraction:0
                        property color ink:panel.tint
                        property color track:Theme.outline
                        onPortionChanged:requestPaint()
                        onInkChanged:requestPaint()
                        onTrackChanged:requestPaint()
                        onPaint:{
                            let c=getContext("2d");c.clearRect(0,0,width,height);c.lineWidth=7;c.lineCap="round"
                            c.strokeStyle=track;c.beginPath();c.arc(77,77,70,0,2*Math.PI);c.stroke()
                            c.strokeStyle=ink;c.beginPath();c.arc(77,77,70,-Math.PI/2,2*Math.PI*portion-Math.PI/2);c.stroke()
                        }
                    }
                    Column{
                        anchors.centerIn:parent;spacing:3
                        Label{anchors.horizontalCenter:parent.horizontalCenter;text:panel.state.paused?"已暂停":panel.stage==="work"?"专注":panel.stage==="short"?"短休息":"长休息";color:panel.tint;font.pixelSize:13}
                        Label{anchors.horizontalCenter:parent.horizontalCenter;text:panel.state.active?panel.state.display:String(panel.plan[panel.stage]).padStart(2,"0")+":00";font.pixelSize:32;font.bold:true;color:Theme.ink}
                        Label{anchors.horizontalCenter:parent.horizontalCenter;text:"本组  "+panel.plan.seq+" / "+panel.plan.cycle+" 轮";color:Theme.secondary;font.pixelSize:12}
                    }
                }
                RowLayout{
                    visible:!panel.state.active;spacing:5
                    Repeater{
                        model:["work","short","long"]
                        GlassButton{required property string modelData;required property int index
                            objectName:"focusStart-"+modelData;Layout.fillWidth:true;padding:4;font.pixelSize:12;accent:panel.next===modelData
                            text:["专注","短休","长休"][index]+" "+panel.plan[modelData]+"′";onClicked:panel.start(modelData)}
                    }
                }
                RowLayout{
                    visible:!!panel.state.active
                    GlassButton{objectName:"focusPause";text:panel.state.paused?"继续":"暂停";accent:true;Layout.fillWidth:true;onClicked:panel.result(panel.clock.toggle())}
                    GlassButton{objectName:"focusFinish";text:panel.state.rest?"跳过休息":"结束并记录";Layout.fillWidth:true;onClicked:panel.result(panel.clock.stop())}
                }
                Label{color:Theme.secondary;font.pixelSize:12;text:"今日目标  "+(panel.today.rounds||0)+" / "+panel.plan.goal+" 轮     ·     "+(panel.today.minutes||0)+" 分钟"}
                Rectangle{Layout.fillWidth:true;implicitHeight:5;radius:3;color:Theme.outline
                    Rectangle{radius:3;height:parent.height;width:parent.width*Math.min(1,(panel.today.rounds||0)/panel.plan.goal);color:panel.tint}}
                RowLayout{
                    GlassButton{text:"今天";quiet:true;accent:panel.days===1;onClicked:panel.days=1}
                    GlassButton{text:"近七天";quiet:true;accent:panel.days===7;onClicked:panel.days=7}
                    Label{Layout.fillWidth:true;horizontalAlignment:Text.AlignRight;color:Theme.ink;font.pixelSize:12;text:(panel.summary.minutes||0)+" 分钟 · "+(panel.summary.rounds||0)+" 轮"}
                }
                RowLayout{
                    visible:panel.days===7;Layout.fillWidth:true
                    Repeater{
                        model:panel.summary.trend||[]
                        Column{
                            required property var modelData
                            Layout.fillWidth:true;Layout.alignment:Qt.AlignBottom
                            Label{anchors.horizontalCenter:parent.horizontalCenter;color:Theme.secondary;text:modelData.minutes;font.pixelSize:11}
                            Rectangle{anchors.horizontalCenter:parent.horizontalCenter;width:13;radius:4;color:panel.tint;height:Math.max(2,48*modelData.minutes/Math.max(1,...panel.summary.trend.map(t=>t.minutes)))}
                            Label{anchors.horizontalCenter:parent.horizontalCenter;color:Theme.secondary;text:modelData.label;font.pixelSize:11}
                        }
                    }
                }
                Repeater{model:panel.summary.rows||[]
                    RowLayout{
                        required property var modelData
                        Layout.fillWidth:true
                        Label{Layout.fillWidth:true;text:parent.modelData.title;elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.ink}
                        Label{text:parent.modelData.minutes+" 分钟 · "+parent.modelData.rounds+" 轮";color:Theme.secondary;font.pixelSize:12}
                    }
                }
            }
        }
    }
}
