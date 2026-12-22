pragma Singleton
import QtQuick

QtObject {
    readonly property bool dark: backend.tools.prefs.appearance==="深色" || (backend.tools.prefs.appearance==="跟随系统" && Qt.styleHints.colorScheme===Qt.Dark)
    readonly property bool warm: backend.tools.prefs.appearance==="暖色"
    readonly property int radius:14
    readonly property int gap:8
    readonly property int duration:motion?145:0
    readonly property int bounce:motion?190:0
    readonly property int slide:motion?260:0
    readonly property int miniFade:motion?90:0
    readonly property int mainCorner:24
    readonly property int miniCorner:25
    readonly property int island:motion?295:0
    readonly property int stagger:motion?25:0
    readonly property int confirmMs:800
    readonly property real press:motion?.96:1
    readonly property real lift:motion?1.012:1
    readonly property real dragLift:motion?1.035:1
    readonly property real spring:1.15
    readonly property real islandSpring:.82
    readonly property color frost:dark?"#dd182437":"#ddfff1e2"
    readonly property bool motion: !backend.tools.prefs.reduce_motion
    readonly property color ink: dark?"#f0f5fc":"#20364d"
    readonly property color secondary: dark?"#bdcde3":"#465f77"
    readonly property color hint: dark?"#a5b8d0":"#637890"
    readonly property color accent: dark?"#92c6ff":"#265e9e"
    readonly property color warning: dark?"#ffab9b":"#a33b38"
    readonly property color success: dark?"#7ae4bf":"#186957"
    readonly property color sheet: dark?"#182437":warm?"#fff7ef":"#f3f8ff"
    readonly property color field: dark?"#132033":warm?"#fffaf5":"#edf3fb"
    readonly property color focused: dark?"#0c1829":"#fcffffff"
    readonly property color card: dark?"#de223249":"#ceffffff"
    readonly property color paper: dark?"#dc101b2c":"#b8ffffff"
    readonly property color divider:dark?"#556c91b5":"#494b688d"
    readonly property color outline:dark?"#7192adc9":warm?"#52a57051":"#474671a1"
    readonly property color stroke: dark?"#39c0ddff":"#e6ffffff"
    readonly property color button: dark?"#354b66":warm?"#f3dfcf":"#dce9f9"
    readonly property color disabledButton: dark?"#2c394b":"#e6e9ee"
    readonly property color dangerButton: dark?"#592f39":"#ffdfdb"
    readonly property color saveButton: dark?"#5b4423":"#ffe4a8"
    readonly property color saveInk: dark?"#ffe1a1":"#704009"
    readonly property color pinButton: dark?"#184940":"#c5eee1"
    readonly property color postButton: dark?"#3a385f":"#e2dfff"
    readonly property color postInk: dark?"#e1dcff":"#44377c"
    readonly property color hover: dark?"#d0496181":"#edffffff"
    readonly property color pressed: dark?"#243650":"#b9cee3"
    readonly property color selected: dark?"#2869c9":"#286aca"
    readonly property color ring: dark?"#8ec5ff":"#397bdf"
}
