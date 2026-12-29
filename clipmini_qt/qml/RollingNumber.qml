import QtQuick

// Three fixed-width digit slots: the unit sign never jumps. A rapid stream of
// updates coalesces into the latest real value, with at most a single transition
// in flight per digit. The accessible value is always the actual, current number.
Item{
    id:counter
    property int value:0
    property int digits:3
    property string suffix:"%"
    property real pixelSize:12
    property bool bold:false
    property color ink:Theme.secondary
    property bool animate:visible&&Theme.motion
    readonly property string formatted:String(Math.max(0,Math.round(value)))
    readonly property real cell:Math.ceil(pixelSize*.72)
    readonly property real fullHeight:Math.ceil(pixelSize*1.55)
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
                objectName:"rollingDigit-"+index
                width:counter.cell;height:counter.fullHeight;clip:true
                readonly property string glyph:{
                    let at=counter.formatted.length-counter.digits+index
                    return at>=0?counter.formatted.charAt(at):""
                }
                property string previous:""
                property string current:""
                property real phase:1
                property int direction:1
                property bool ready:false
                function jump(){
                    roll.stop();previous=glyph;current=glyph;phase=1
                }
                function update(){
                    if(!ready||!counter.animate){jump();return}
                    if(roll.running||glyph===current)return
                    previous=current
                    direction=glyph!==""&&previous!==""&&Number(glyph)<Number(previous)?-1:1
                    current=glyph;phase=0;roll.start()
                }
                Component.onCompleted:{jump();ready=true}
                onGlyphChanged:if(ready)update()
                Connections{target:counter;function onAnimateChanged(){if(!counter.animate)slot.jump()}}
                NumberAnimation{
                    id:roll;target:slot;property:"phase";from:0;to:1
                    duration:Theme.numberTime;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve
                    onFinished:{slot.previous=slot.current;slot.update()}
                }
                Text{
                    width:parent.width;height:parent.height;y:-slot.direction*slot.phase*height
                    text:slot.previous;font.pixelSize:counter.pixelSize;font.bold:counter.bold
                    color:counter.ink;verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter
                    Accessible.ignored:true;visible:slot.phase<1
                }
                Text{
                    width:parent.width;height:parent.height;y:slot.direction*(1-slot.phase)*height
                    text:slot.current;font.pixelSize:counter.pixelSize;font.bold:counter.bold
                    color:counter.ink;verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter
                    Accessible.ignored:true
                }
            }
        }
        Text{
            id:unit;height:counter.fullHeight
            text:counter.suffix;font.pixelSize:counter.pixelSize;font.bold:counter.bold;color:counter.ink
            verticalAlignment:Text.AlignVCenter;Accessible.ignored:true
        }
    }
}
