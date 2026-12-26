import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// This surface stores only keyed geometry. The source views own the content.
Popup {
    id:board
    property bool compact:false
    parent:Overlay.overlay
    anchors.centerIn:parent
    width:Math.max(1,parent.width-(compact?12:36))
    height:Math.max(1,parent.height-(compact?12:36))
    padding:compact?9:15
    modal:true
    objectName:compact?"miniBoard":"mainBoard"
    closePolicy:Popup.CloseOnEscape
    background:SheetSurface{}
    property var sourceView:null
    property string scope:""
    property string title:""
    property var cards:[]
    property var positions:({})
    property var preserved:({})
    property var previous:null
    property real maxBottom:0
    property real maxRight:0
    property string selected:""
    property string issue:""
    property int front:0
    property var drag:null
    readonly property int tileW:compact?152:202
    readonly property int tileH:compact?98:116
    readonly property real pitch:tileH+12
    function resizeExtent(){
        let right=0,bottom=0
        for(let p of Object.values(positions)){
            right=Math.max(right,p.x+tileW)
            bottom=Math.max(bottom,p.y+tileH)
        }
        maxRight=right;maxBottom=bottom
    }
    function present(view){
        if(!view||!backend.flush())return
        let data=view.placement()
        if(!data)return
        sourceView=view
        scope=(compact?"mini:":"main:")+data.scope
        title=data.title
        previous=null;selected="";issue="";front=0;drag=null
        let saved=backend.tools.readPlacement(scope),next={},unsaved=[]
        preserved=saved
        let rows=data.rows.map(r=>({key:backend.tools.layoutId(String(r.uid)),uid:r.uid,kind:r.kind||"",title:r.title||"",image:r.image||""}))
        for(let r of rows){
            let p=saved[r.key]
            if(p&&Number.isFinite(p.x)&&Number.isFinite(p.y)&&Number.isFinite(p.z)){
                next[r.key]=p;front=Math.max(front,p.z)
            }else unsaved.push(r)
        }
        let cols=Math.max(1,Math.floor((width-padding*2-14)/(tileW+12)))
        let filled=new Set()
        for(let p of Object.values(next)){
            let left=Math.floor((p.x-8)/(tileW+12)),top=Math.floor((p.y-8)/pitch)
            for(let x=left;x<=left+1;x++)for(let y=top;y<=top+1;y++)
                if(x>=0&&x<cols&&y>=0&&Math.abs(8+x*(tileW+12)-p.x)<tileW+4&&Math.abs(8+y*pitch-p.y)<tileH+4)filled.add(y*cols+x)
        }
        let i=0
        for(let r of unsaved){
            while(filled.has(i))i++
            next[r.key]={x:8+i%cols*(tileW+12),y:8+Math.floor(i/cols)*pitch,z:0}
            i++
        }
        positions=next;cards=rows
        resizeExtent()
        surface.contentX=0;surface.contentY=0
        open()
    }
    function commit(next){
        if(!backend.tools.storePlacement(scope,Object.assign({},preserved,next))){issue="未保存，请检查本机存储";return false}
        previous=positions;positions=next;issue=""
        resizeExtent()
        return true
    }
    function tidy(){
        let cols=Math.max(1,Math.floor((surface.width-12)/(tileW+12)))
        let next={}
        cards.forEach((r,i)=>next[r.key]={x:8+i%cols*(tileW+12),y:8+Math.floor(i/cols)*pitch,z:0})
        if(commit(next)){surface.contentX=0;surface.contentY=0}
    }
    function activate(uid){
        let view=sourceView
        close()
        Qt.callLater(()=>{if(view&&view.visible)view.openPlaced(uid)})
    }
    onClosed:{drag=null;cards=[];positions=({});preserved=({});sourceView=null;previous=null}
    ColumnLayout{
        anchors.fill:parent;spacing:7
        RowLayout{
            Layout.fillWidth:true;spacing:4
            Label{Layout.fillWidth:true;elide:Text.ElideRight;font.pixelSize:board.compact?14:17;font.bold:true;color:Theme.ink;text:board.title+" · "+board.cards.length}
            GlassButton{quiet:true;text:"撤销";padding:5;enabled:!!board.previous&&!board.drag;onClicked:{if(board.commit(board.previous))board.previous=null}}
            GlassButton{quiet:true;text:"整齐排列";padding:5;enabled:board.cards.length>0&&!board.drag;onClicked:board.tidy()}
            GlassButton{objectName:"returnBoard";text:"返回";accent:true;padding:6;onClicked:board.close()}
        }
        Rectangle{
            Layout.fillWidth:true;Layout.fillHeight:true;radius:14;clip:true
            color:Theme.dark?"#172331":"#eaf0f7"
            Canvas{
                anchors.fill:parent
                property color dots:Theme.dark?"#3a5266":"#cbd8e7"
                onDotsChanged:requestPaint()
                onPaint:{
                    let c=getContext("2d")
                    c.clearRect(0,0,width,height);c.fillStyle=dots
                    for(let i=10;i<width;i+=18)for(let j=10;j<height;j+=18)c.fillRect(i,j,1.4,1.4)
                }
            }
            Flickable{
                id:surface;objectName:"placementSurface"
                anchors.fill:parent;anchors.margins:3;clip:true
                contentWidth:Math.max(width,board.maxRight+16)+(board.drag?board.tileW:0)
                contentHeight:Math.max(height,board.maxBottom+16)+(board.drag?board.tileH:0)
                boundsBehavior:Flickable.StopAtBounds
                ScrollBar.vertical:ScrollBar{}
                ScrollBar.horizontal:ScrollBar{}
                Repeater{
                    model:board.cards
                    delegate:Rectangle{
                        id:tile
                        required property var modelData
                        required property int index
                        objectName:"placedCard"+index
                        readonly property var saved:board.positions[modelData.key]||{x:8,y:8,z:0}
                        readonly property bool moving:board.drag===motion
                        readonly property bool picked:board.selected===modelData.key
                        x:moving?motion.tx:saved.x
                        y:moving?motion.ty:saved.y
                        z:moving?board.front+2:picked?board.front+1:saved.z
                        width:board.tileW;height:board.tileH
                        color:Theme.dark?"#26364b":"#ffffff"
                        radius:13
                        border.color:moving||picked?Theme.accent:Theme.outline
                        border.width:moving?2:1
                        scale:moving?1.018:1
                        Behavior on scale{enabled:Theme.motion;NumberAnimation{duration:110;easing.type:Easing.OutCubic}}
                        ColumnLayout{
                            anchors.fill:parent;anchors.margins:11;spacing:5
                            RowLayout{
                                Rectangle{width:6;height:6;radius:3;color:[Theme.accent,Theme.success,"#ca8637","#966ca8"][tile.index%4]}
                                Label{Layout.fillWidth:true;text:tile.modelData.kind||board.title;textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.secondary;font.pixelSize:11}
                                Label{text:"⠿";color:Theme.secondary;font.pixelSize:14}
                            }
                            RowLayout{
                                Layout.fillWidth:true;Layout.fillHeight:true;spacing:7
                                Image{
                                    visible:!!tile.modelData.image;source:tile.modelData.image
                                    Layout.preferredWidth:54;Layout.fillHeight:true;sourceSize.width:144;sourceSize.height:120;asynchronous:true;fillMode:Image.PreserveAspectFit
                                }
                                Label{
                                    Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumWidth:0;Layout.minimumHeight:0
                                    text:tile.modelData.title;textFormat:Text.PlainText;font.pixelSize:board.compact?13:14
                                    wrapMode:Text.Wrap;elide:Text.ElideRight;maximumLineCount:board.compact?3:4
                                    color:Theme.ink;verticalAlignment:Text.AlignTop;clip:true
                                }
                            }
                        }
                        MouseArea{
                            id:motion;anchors.fill:parent;preventStealing:true;hoverEnabled:true
                            cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
                            property real tx:0
                            property real ty:0
                            property point start
                            property point pointer
                            property real grabX:0
                            property real grabY:0
                            function locate(){
                                tx=Math.max(4,Math.round(surface.contentX+pointer.x-grabX))
                                ty=Math.max(4,Math.round(surface.contentY+pointer.y-grabY))
                            }
                            onPressed:e=>{
                                surface.cancelFlick()
                                board.selected=tile.modelData.key
                                pointer=mapToItem(surface,e.x,e.y);start=pointer
                                grabX=e.x;grabY=e.y
                            }
                            onPositionChanged:e=>{
                                if(!pressed)return
                                pointer=mapToItem(surface,e.x,e.y)
                                if(!tile.moving&&Math.hypot(pointer.x-start.x,pointer.y-start.y)<4)return
                                locate()
                                board.drag=motion
                            }
                            onReleased:e=>{
                                if(!tile.moving)return
                                let next=Object.assign({},board.positions)
                                next[tile.modelData.key]={x:tx,y:ty,z:++board.front}
                                board.commit(next)
                                board.drag=null
                            }
                            onCanceled:if(tile.moving)board.drag=null
                            onDoubleClicked:if(!tile.moving)board.activate(tile.modelData.uid)
                        }
                    }
                }
                Timer{
                    interval:22;repeat:true;running:!!board.drag
                    onTriggered:{
                        let p=board.drag.pointer
                        let dx=p.x<18?-9:p.x>surface.width-18?9:0
                        let dy=p.y<18?-9:p.y>surface.height-18?9:0
                        if(!dx&&!dy)return
                        surface.contentX=Math.max(0,Math.min(surface.contentWidth-surface.width,surface.contentX+dx))
                        surface.contentY=Math.max(0,Math.min(surface.contentHeight-surface.height,surface.contentY+dy))
                        board.drag.locate()
                    }
                }
            }
            Label{anchors.centerIn:parent;visible:!board.cards.length;text:"当前没有可排布的内容";color:Theme.secondary}
        }
        Label{Layout.fillWidth:true;elide:Text.ElideRight;font.pixelSize:11;color:board.issue?Theme.warning:Theme.secondary
            text:board.issue||"拖动卡片摆放 · 双击打开 · 位置保存在本机"}
    }
}
