import QtQuick

// H / Mechanical flip board: independent plates and a physical center seam.
// The label never participates in document text, pointer routing or persistence.
Item {
    id:counter
    clip:true
    property int value:1
    property int initialValue:value
    property double initialAt:0
    property int slots:Math.max(2,String(Math.max(1,value)).length)
    property real digitWidth:9
    property real plateHeight:16
    property bool emphasized:false
    readonly property bool animate:Theme.motion && visible && !!Window.window && Window.window.visible
    readonly property string formatted:String(Math.max(1,value)).padStart(2,"0")
    readonly property color plate:Theme.dark?"#4c493f":"#eee0c1"
    readonly property color rim:Theme.dark?"#b6afa0":"#786b57"
    readonly property color hinge:Theme.dark?"#74766a":"#b5a88b"
    readonly property color ink:Theme.dark?"#f3e8cd":"#493e32"
    readonly property real gap:1
    implicitWidth:slots*digitWidth+(slots-1)*gap
    implicitHeight:plateHeight
    Accessible.role:Accessible.StaticText
    Accessible.name:"第"+value+"条"
    function glyph(n,i){
        if(n<=0)return ""
        let t=String(n).padStart(2,"0")
        let j=i-(slots-t.length)
        return j>=0?t.charAt(j):""
    }
    // Keep a column for the third digit without displaying a spurious leading zero.
    Row{
        anchors.centerIn:parent
        spacing:counter.gap
        Repeater{
            model:counter.slots
            delegate:Item{
                id:tile
                required property int index
                objectName:"indexPlate-"+index
                width:counter.digitWidth;height:counter.plateHeight
                readonly property string destination:counter.glyph(counter.value,index)
                property string before:""
                property string after:""
                property real phase:1
                property bool ready:false
                property bool turning:flip.running
                readonly property string displayed:phase<.5?before:after
                visible:before!==""||after!==""
                function settle(){
                    flip.stop();before=destination;after=destination;phase=1
                }
                function advance(startPhase){
                    if(!ready)return
                    if(!counter.animate){settle();return}
                    if(after===destination)return
                    // A fast reversal starts from the currently legible face.
                    let current=displayed
                    flip.stop();before=current;after=destination
                    phase=startPhase===undefined?0:Math.max(0,Math.min(1,startPhase))
                    if(phase>=1){settle();return}
                    flip.from=phase;flip.duration=Math.max(1,180*(1-phase))
                    flip.restart()
                }
                Component.onCompleted:{
                    before=counter.animate?counter.glyph(counter.initialValue,index):destination
                    after=before;phase=1;ready=true
                    if(before!==destination)advance(counter.initialAt>0?(Date.now()-counter.initialAt)/180:0)
                }
                onDestinationChanged:advance(0)
                Connections{
                    target:counter
                    function onAnimateChanged(){if(!counter.animate)tile.settle()}
                }
                NumberAnimation {
                    id:flip;target:tile;property:"phase";from:0;to:1
                    duration:180;easing.type:Easing.InOutSine
                    onFinished:{tile.before=tile.after}
                }
                Rectangle {
                    anchors.fill:parent;radius:1.5;antialiasing:true
                    color:counter.plate;border.width:1
                    border.color:counter.emphasized?Theme.accent:counter.rim
                }
                // Static plates retain only one text node. Build transient
                // hinged halves for the changed digit, then release them.
                Text{
                    anchors.fill:parent;visible:!tile.turning
                    text:tile.after
                    horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                    font.family:"Consolas";font.pixelSize:Math.max(8,Math.round(tile.height*.71))
                    font.weight:Font.DemiBold;color:counter.ink;Accessible.ignored:true
                }
                Loader{
                    anchors.fill:parent
                    active:tile.turning
                    sourceComponent:Component{
                        Item{
                            component Half:Item{
                                id:half
                                required property string digit
                                required property bool lower
                                clip:true
                                width:tile.width;height:tile.height/2
                                Text{
                                    width:half.width;height:tile.height
                                    y:half.lower?-tile.height/2:0
                                    text:half.digit
                                    horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                                    font.family:"Consolas";font.pixelSize:Math.max(8,Math.round(tile.height*.71))
                                    font.weight:Font.DemiBold;color:counter.ink;Accessible.ignored:true
                                }
                            }
                            Half{digit:tile.after;lower:false}
                            Half{digit:tile.before;lower:true;y:height}
                            Item{
                                visible:tile.phase<.5
                                width:tile.width;height:tile.height/2
                                transform:Scale{origin.x:tile.width/2;origin.y:tile.height/2;yScale:Math.max(0,1-2*tile.phase)}
                                Rectangle{anchors.fill:parent;color:counter.plate;radius:1}
                                Half{digit:tile.before;lower:false}
                            }
                            Item{
                                visible:tile.phase>=.5
                                width:tile.width;height:tile.height/2;y:height
                                transform:Scale{origin.x:tile.width/2;origin.y:0;yScale:Math.max(0,2*tile.phase-1)}
                                Rectangle{anchors.fill:parent;color:counter.plate;radius:1}
                                Half{digit:tile.after;lower:true}
                            }
                        }
                    }
                }
                Rectangle{
                    x:1;width:parent.width-2;height:1; y:Math.floor(parent.height/2)
                    color:counter.hinge;opacity:.78
                }
            }
        }
    }
}
