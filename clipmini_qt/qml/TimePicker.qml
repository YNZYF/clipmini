import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: picker
    property bool compact:false
    objectName:compact?"floatTimePicker":"mainTimePicker"
    parent:Overlay.overlay
    anchors.centerIn:parent
    modal:true
    width:Math.min(334,parent.width-16);height:Math.min(312,parent.height-16)
    padding:16
    signal selected(string value)
    function choose(clock){
        const parts=(clock || backend.dueIn(5).clock).split(":")
        open()
        for(let i=0;i<3;i++)wheels.itemAt(i).currentIndex=Number(parts[i]||0)
    }
    function confirm(){
        const values=[]
        for(let i=0;i<3;i++)values.push(String(wheels.itemAt(i).currentIndex).padStart(2,"0"))
        selected(values.join(":"))
        close()
    }
    background:Rectangle{radius:22;color:Theme.sheet;border.color:Theme.stroke}
    ColumnLayout{
        anchors.fill:parent;spacing:7
        RowLayout{
            Label{text:"截止时间";font.bold:true;font.pixelSize:17;Layout.fillWidth:true;color:Theme.ink}
            GlassButton{text:"整分";onClicked:wheels.itemAt(2).currentIndex=0}
        }
        RowLayout{
            Repeater{model:["时","分","秒"]
                Label{required property string modelData;text:modelData;Layout.fillWidth:true;horizontalAlignment:Text.AlignHCenter;color:Theme.secondary}
            }
        }
        Item{
            Layout.fillWidth:true;Layout.fillHeight:true
            Rectangle{anchors.verticalCenter:parent.verticalCenter;width:parent.width;height:parent.height/5;radius:12;color:Theme.field;border.color:Theme.stroke}
            RowLayout{
                anchors.fill:parent
                Repeater{
                    id:wheels;model:3
                    Tumbler{
                        id:wheel
                        required property int index
                        objectName:(picker.compact?"floatWheel":"mainWheel")+index
                        Accessible.name:["小时","分钟","秒"][index]
                        model:index===0?24:60
                        visibleItemCount:5;wrap:true
                        Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0
                        delegate:Text{
                            required property int index
                            text:String(index).padStart(2,"0")
                            color:wheel.currentIndex===index?Theme.accent:Theme.ink
                            font.pixelSize:wheel.currentIndex===index?22:17
                            font.bold:wheel.currentIndex===index
                            horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                            opacity:Math.max(.28,1-Math.abs(Tumbler.displacement)*.31)
                            TapHandler{onTapped:wheel.currentIndex=parent.index}
                        }
                        WheelHandler{onWheel:event=>{wheel.currentIndex=(wheel.currentIndex+(event.angleDelta.y>0?-1:1)+wheel.count)%wheel.count;event.accepted=true}}
                    }
                }
            }
        }
        RowLayout{
            GlassButton{text:"取消";Layout.fillWidth:true;onClicked:picker.close()}
            GlassButton{text:"确定";accent:true;Layout.fillWidth:true;onClicked:picker.confirm()}
        }
    }
}
