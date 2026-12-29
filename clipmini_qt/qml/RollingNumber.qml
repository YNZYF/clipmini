import QtQuick
Item{
    id:counter
    property int value:0
    property int digits:3
    property string digitPrefix:"rollingDigit-"
    property string suffix:"%"
    property real pixelSize:12
    property bool bold:false
    property color ink:Theme.secondary
    property bool animate:visible&&Theme.motion
    readonly property string formatted:String(Math.max(0,Math.round(value)))
    readonly property real cell:Math.ceil(pixelSize*.72)
    readonly property real fullHeight:Math.ceil(pixelSize*1.55)
    property int lastValue:value
    signal numberChanged(int trend)
    onValueChanged:{let dir=Math.sign(value-lastValue);lastValue=value;numberChanged(dir)}
    implicitWidth:digits*cell+unit.implicitWidth
    implicitHeight:fullHeight
    Accessible.role:Accessible.StaticText
    Accessible.name:formatted+suffix
    Row{
        anchors.centerIn:parent;spacing:0
        Repeater{
            model:counter.digits
            delegate:Item{
                id:slot
                required property int index
                objectName:counter.digitPrefix+index
                width:counter.cell;height:counter.fullHeight;clip:true
                property string current:""
                property real wheel:0
                property real destination:0
                property real opacityValue:1
                property bool ready:false
                readonly property real phase:roll.running?Math.min(.999,1-Math.abs(destination-wheel)/Math.max(1,Math.abs(destination-roll.from))):1
                function actual(){
                    const text=String(Math.max(0,Math.round(counter.value)))
                    let at=text.length-counter.digits+index
                    return at>=0?text.charAt(at):""
                }
                function numeral(x){return ((x%10)+10)%10}
                function jump(){
                    roll.stop();current=actual();wheel=current===""?0:Number(current);destination=wheel;opacityValue=current===""?0:1
                }
                function update(trend){
                    const next=actual()
                    if(!ready||!counter.animate){jump();return}
                    if(next===current)return
                    roll.stop()
                    if(next===""){current=next;opacityValue=0;return}
                    if(current===""){
                        destination=Number(next);wheel=destination-(trend<0?-1:1);opacityValue=1
                    }else{
                        // Keep current fractional wheel position, but target the
                        // nearest matching digit in the overall number's direction.
                        let base=Math.round(wheel),n=Number(next),d=n-numeral(base)
                        if(trend>0&&d<0)d+=10
                        if(trend<0&&d>0)d-=10
                        if(d===0&&Math.abs(wheel-base)>.02){destination=base}
                        else destination=base+d
                        opacityValue=1
                    }
                    current=next;roll.from=wheel;roll.to=destination;roll.start()
                }
                Component.onCompleted:{jump();ready=true}
                Connections{
                    target:counter
                    function onNumberChanged(trend){slot.update(trend)}
                    function onAnimateChanged(){if(!counter.animate)slot.jump()}
                    function onDigitsChanged(){slot.jump()}
                }
                Behavior on opacityValue{enabled:slot.ready&&counter.animate;NumberAnimation{duration:Theme.numberTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.digitCurve}}
                NumberAnimation{
                    id:roll;target:slot;property:"wheel"
                    duration:Theme.numberTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.digitCurve
                    onFinished:{slot.wheel=slot.numeral(Math.round(slot.destination));slot.destination=slot.wheel}
                }
                Repeater{
                    model:3
                    delegate:Text{
                        required property int index
                        readonly property real step:Math.floor(slot.wheel)+index-1
                        readonly property real offset:step-slot.wheel
                        width:slot.width;height:slot.height;y:offset*height
                        text:String(slot.numeral(step));font.pixelSize:counter.pixelSize;font.bold:counter.bold
                        color:counter.ink;verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter
                        Accessible.ignored:true;opacity:slot.opacityValue*Math.max(0,1-Math.pow(Math.abs(offset),2))
                    }
                }
            }
        }
        Text{id:unit;height:counter.fullHeight;text:counter.suffix;font.pixelSize:counter.pixelSize;font.bold:counter.bold;color:counter.ink;verticalAlignment:Text.AlignVCenter;Accessible.ignored:true}
    }
}
