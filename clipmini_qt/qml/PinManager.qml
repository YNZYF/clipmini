import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item{
    id:manager
    property var windows:({})
    property bool hidden:false
    property int count:backend.desktopPins.cards.length
    function sync(){
        let rows=backend.desktopPins.cards
        let active=Object.assign({},windows)
        for(let key of Object.keys(active)){
            if(!rows.some(r=>r.id===key)){
                active[key].hide();active[key].destroy();delete active[key]
            }
        }
        for(let row of rows){
            if(active[row.id])active[row.id].row=row
            else{
                let win=component.createObject(manager,{row:row})
                if(!win)continue
                win.initialize()
                active[row.id]=win
                if(!hidden)win.show()
            }
        }
        windows=active
    }
    function toggle(){
        hidden=!hidden
        for(let key of Object.keys(windows)){
            let win=windows[key]
            if(hidden){win.save();win.hide()}else win.show()
        }
    }
    function open(){list.open()}
    function saveAll(){for(let key of Object.keys(windows))windows[key].save()}
    Component{id:component;DesktopCard{}}
    Component.onCompleted:sync()
    Connections{target:backend.desktopPins;function onChanged(){manager.sync()}}
    Popup{
        id:list
        parent:Overlay.overlay;anchors.centerIn:parent
        modal:true;width:Math.min(500,parent.width-32);height:Math.min(450,parent.height-32)
        padding:14;background:SheetSurface{}
        ColumnLayout{
            anchors.fill:parent
            RowLayout{
                Label{text:"桌面贴签 "+manager.count+" / 20";font.bold:true;font.pixelSize:17;color:Theme.ink;Layout.fillWidth:true}
                GlassButton{text:manager.hidden?"显示全部":"隐藏全部";onClicked:manager.toggle()}
                GlassButton{text:"关闭";onClicked:list.close()}
            }
            ListView{
                Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:3
                model:backend.desktopPins.cards
                delegate:RowLayout{
                    required property var modelData
                    width:ListView.view.width;height:44
                    Image{visible:modelData.kind==="image";source:modelData.image||"";Layout.preferredWidth:44;Layout.preferredHeight:40;fillMode:Image.PreserveAspectFit}
                    Label{Layout.fillWidth:true;text:modelData.kind==="image"?"图片":modelData.text||"";elide:Text.ElideRight;textFormat:Text.PlainText;color:Theme.ink}
                    GlassButton{text:"查看";onClicked:{let w=manager.windows[modelData.id];if(w){w.show();w.raise();w.requestActivate()}}}
                    GlassButton{text:"移除";onClicked:backend.desktopPins.remove(modelData.id)}
                }
                Label{anchors.centerIn:parent;visible:manager.count===0;color:Theme.secondary;text:"从剪贴板或待办拖出贴签，也可以钉住截图"}
            }
            Label{text:"贴签与位置仅保存在本机";color:Theme.secondary;font.pixelSize:12}
        }
    }
}
