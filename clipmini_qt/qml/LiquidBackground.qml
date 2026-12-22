import QtQuick
import QtQuick.Window
Item {
    id:root
    objectName:"liquidBackground"
    property real time:0
    readonly property bool playing:visible && Theme.motion && Window.window && Window.window.visible && Window.window.visibility!==Window.Minimized
    readonly property bool compiled:water.status===ShaderEffect.Compiled
    readonly property bool gpu:GraphicsInfo.api!==GraphicsInfo.Software && water.status!==ShaderEffect.Error
    readonly property color sky:Theme.dark?"#152848":Theme.warm?"#ffd7ae":"#9fd8ff"
    readonly property color pool:Theme.dark?"#165361":Theme.warm?"#f3b9ab":"#97ebe0"
    readonly property color bloom:Theme.dark?"#443169":Theme.warm?"#f5c5df":"#c4adff"
    readonly property color shine:Theme.dark?"#62b5df":"#ffffff"
    property point light:Theme.motion && follow.hovered?Qt.point(follow.point.position.x/width-.5,follow.point.position.y/height-.5):Qt.point(-.22,-.17)
    Behavior on light{enabled:Theme.motion;PropertyAnimation{duration:475;easing.type:Easing.OutCubic}}
    HoverHandler{id:follow}
    Timer{interval:root.gpu?33:65;repeat:true;running:root.playing
        onTriggered:root.time=(root.time+interval*Math.PI/19000)%(2*Math.PI)}
    ShaderEffect{
        id:water;objectName:"liquidShader";anchors.fill:parent
        visible:root.gpu
        property real phase:root.time
        property real aspect:width/Math.max(1,height)
        property vector2d pointer:Qt.vector2d(root.light.x,root.light.y)
        property color sky:root.sky
        property color pool:root.pool
        property color bloom:root.bloom
        property color shine:root.shine
        fragmentShader:GraphicsInfo.api!==GraphicsInfo.Software?backend.tools.liquidShader:""
    }
    Item{
        anchors.fill:parent;clip:true;visible:!root.gpu
        Rectangle{anchors.fill:parent;gradient:Gradient{
            GradientStop{position:0;color:root.sky}
            GradientStop{position:1;color:root.bloom}
        }}
        Repeater{
            model:3
            Rectangle{
                required property int index
                width:Math.max(parent.width,parent.height)*1.45;height:width*.72
                x:parent.width*(.23+.16*index+.23*Math.cos(root.time+index))-.5*width
                y:parent.height*(.6+.13*index+.21*Math.sin(root.time+index))-.19*height
                radius:height/2;rotation:16*Math.sin(root.time+index)
                color:root.pool;opacity:.34;border.color:root.shine;border.width:2
            }
        }
    }
    Rectangle{anchors.fill:parent;color:Theme.sheet;opacity:Theme.dark?.23:.30}
}
