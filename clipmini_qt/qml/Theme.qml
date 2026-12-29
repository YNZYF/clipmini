pragma Singleton
import QtQuick

QtObject {
    readonly property int tone:["松烟","杏茶","暮紫"].indexOf(backend.tools.prefs.appearance)
    function paint(a,b,c,d){return [a,b,c][tone]||d}
    readonly property bool dark: backend.tools.prefs.appearance==="深色" || (backend.tools.prefs.appearance==="跟随系统" && Qt.styleHints.colorScheme===Qt.Dark)
    readonly property color porcelain:paint("#f3faf5","#fff8ed","#f9f6ff","#f7f9fc")
    readonly property color cobalt:paint("#236954","#955026","#684a94","#164f9d")
    readonly property color lapis:"#102535"
    readonly property color gold:"#ebbd73"
    readonly property color jade:paint("#528f63","#c99452","#8873ba","#429a89")
    readonly property color clay:paint("#ac8159","#b65d38","#b56489","#bd644e")
    readonly property color ground:dark?lapis:porcelain
    readonly property color ceramicEdge:paint("#c2e3d8","#f1d6b3","#dbcef3",dark?"#193f49":"#e2edf8")
    readonly property color mist:paint("#d8eee4","#f8e2c9","#eae1fa",dark?"#162f40":"#eff6fc")
    readonly property color fallback:dark?"#f3152d3d":"#f5f7f9fc"
    readonly property real motifAlpha:dark?.26:.17
    readonly property int flowStrength:Math.max(0,Math.min(2,backend.tools.prefs.flow_strength))
    // Index zero keeps the original layered look for existing installations.
    readonly property var effects:["随主题组合","水墨晕染","液态融合球","祥云流动","分层流波",
        "磁流体尖峰","雨打玻璃","星尘漩涡","沙丘流纹","熔岩灯","油膜虹彩","深海荧光","蜂蜜琥珀"]
    readonly property int effectIndex:Math.max(0,Math.min(effects.length-1,backend.tools.prefs.flow_effect))
    readonly property int frameMs:43
    readonly property int calmFrameMs:72
    readonly property int sceneFade:240
    readonly property int magneticMs:680
    readonly property int trailMs:1450
    readonly property real phaseSpeed:.00034
    readonly property int floodMs:390
    readonly property int waveMs:360
    readonly property int rippleMs:640
    property point flowPointer:Qt.point(-2,-2)
    property point themeOrigin:Qt.point(.5,.5)
    readonly property int radius:14
    readonly property int gap:8
    // One motion vocabulary. Curves only affect visual interpolation, never
    // delay an action. Qt uses three control-points per cubic segment.
    readonly property var enterCurve:[.16,1,.30,1,1,1]
    readonly property var menuCurve:[.19,1,.27,1,1,1]
    readonly property var digitCurve:[.20,.72,.22,1,1,1]
    readonly property var exitCurve:[.4,0,.2,1,1,1]
    readonly property var settleCurve:[.22,.8,.35,1.035,.59,1.035,.76,1.035,.86,1,1,1]
    readonly property var dockCurve:[.18,.65,.38,1.024,.64,1.024,.79,1.024,.84,1,1,1]
    readonly property var miniCurve:[.16,.63,.30,1,.49,1,.58,1,.62,.944,.72,.944,.83,.944,.88,1,1,1]
    function travelTime(distance, ms) {
        return motion ? Math.max(minimumTime, Math.round(ms*Math.min(1,Math.sqrt(Math.max(0,distance))))) : 0
    }
    readonly property int reorderTime:motion?210:0
    readonly property int ringTime:motion?155:0
    readonly property int numberTime:motion?230:0
    readonly property int pressTime:motion?75:0
    readonly property int duration:motion?145:0
    readonly property int bounce:motion?190:0
    readonly property int slide:motion?260:0
    readonly property int miniFade:motion?255:0
    readonly property int pageTime:motion?255:0
    readonly property int feedback:motion?125:0
    readonly property int leaveTime:motion?120:0
    readonly property int minimumTime:motion?45:0
    readonly property real pageTravel:motion?12:0
    readonly property real markScale:motion?.58:1
    readonly property real bellScale:motion?.87:1
    readonly property real panelScale:motion?.965:1
    readonly property real checkPress:motion?.89:1
    readonly property color shade:dark?"#42071320":"#23153557"
    readonly property color highlight:paint("#bfded0","#f3ceac","#dccdf3",dark?"#534637":"#d8e8fc")
    readonly property color hoverTint:dark?"#20ebbd73":"#12164f9d"
    readonly property color switchOff:dark?"#59717c":"#879caf"
    readonly property color confirmed:"#167253"
    readonly property int mainCorner:30
    readonly property int miniCorner:28
    readonly property int island:motion?295:0
    readonly property int stagger:motion?25:0
    readonly property int confirmMs:800
    // Compile the short-lived cue only when a real button action uses it.
    // A dormant Loader in every toolbar/list/settings button added measurable
    // idle memory even when Windows had disabled animations.
    property var cueFactory:null
    function newCue(parent,props){
        if(!cueFactory)cueFactory=Qt.createComponent(Qt.resolvedUrl("MotionCue.qml"))
        return cueFactory.status===Component.Ready?cueFactory.createObject(parent,props):null
    }
    readonly property real press:motion?.92:1
    readonly property real lift:motion?1.012:1
    readonly property real dragLift:motion?1.075:1
    readonly property real spring:1.15
    readonly property real islandSpring:.82
    readonly property color glaze:dark?"#78ebbd73":"#62164f9d"
    readonly property color foot:dark?"#20112e37":"#11164f9d"
    readonly property color frost:dark?"#ed102535":"#eaf7f9fc"
    readonly property bool motion: backend.tools.systemMotion && !backend.tools.prefs.reduce_motion
    // Scale only off-screen decoration buffers, in physical pixels, not UI geometry.
    function textureScale(w,h,dpr,budget){
        return Math.min(Math.max(1,dpr),Math.sqrt(budget/Math.max(1,w*h)))
    }
    readonly property color ink:paint("#173a31","#482d20","#332548", dark?"#f0f5fc":"#20364d")
    readonly property color secondary:paint("#42665a","#735641","#65557b", dark?"#bdcde3":"#465f77")
    readonly property color hint: dark?"#a5b8d0":"#637890"
    readonly property color accent: dark?gold:cobalt
    readonly property color warning: dark?"#ffab9b":"#a33b38"
    readonly property color success: dark?"#7ae4bf":"#186957"
    readonly property color sheet: dark?"#152f40":porcelain
    readonly property color field:paint("#e9f5ee","#fdf1df","#f3edfc", dark?"#102431":"#edf3fb")
    readonly property color focused: dark?"#0c1829":"#fcffffff"
    readonly property color card: dark?"#d81e3949":"#ceffffff"
    readonly property color paper: dark?"#dc101b2c":"#b8ffffff"
    readonly property color divider:dark?"#556c91b5":"#494b688d"
    readonly property color outline:dark?"#7192adc9":"#474671a1"
    readonly property color stroke: dark?"#39c0ddff":"#e6ffffff"
    readonly property color button:paint("#daeee5","#f6e4ce","#eae2f8", dark?"#2b4657":"#dce9f9")
    readonly property color disabledButton: dark?"#2c394b":"#e6e9ee"
    readonly property color dangerButton: dark?"#592f39":"#ffdfdb"
    readonly property color saveButton: dark?"#5b4423":"#ffe4a8"
    readonly property color saveInk: dark?"#ffe1a1":"#704009"
    readonly property color pinButton: dark?"#184940":"#c5eee1"
    readonly property color postButton: dark?"#3a385f":"#e2dfff"
    readonly property color postInk: dark?"#e1dcff":"#44377c"
    readonly property color hover: dark?"#d0496181":"#edffffff"
    readonly property color pressed: dark?"#243650":"#b9cee3"
    readonly property color selected: dark?"#926325":cobalt
    readonly property color ring: dark?gold:cobalt
}
