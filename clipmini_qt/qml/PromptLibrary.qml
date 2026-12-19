import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id:library
    parent:Overlay.overlay
    anchors.centerIn:parent
    modal:true
    width:Math.min(416,parent.width-30)
    height:Math.min(428,parent.height-44)
    padding:16
    signal chosen(string value)
    property string error:""
    property string original:""
    function showList(value){
        name.clear();body.text=value;error="";original=""
        saved.currentIndex=0
        open()
    }
    background:Rectangle{radius:20;color:Theme.sheet;border.color:Theme.stroke}
    ColumnLayout{
        anchors.fill:parent
        RowLayout{
            Label{text:"常用提示词";font.bold:true;font.pixelSize:18;Layout.fillWidth:true}
            GlassButton{text:"关闭";onClicked:library.close()}
        }
        GlassChoice{
            id:saved;Layout.fillWidth:true
            model:["＋ 新建提示词"].concat(backend.assistant.prompts.map(p=>p.name))
            onActivated:{
                let row=backend.assistant.prompts[currentIndex-1]
                library.original=name.text=row?row.name:""
                body.text=row?row.body:""
                library.error=""
            }
        }
        GlassField{id:name;Layout.fillWidth:true;placeholderText:"名称，如智利买家回复";maximumLength:36}
        ScrollView{
            Layout.fillHeight:true;Layout.fillWidth:true;clip:true
            TextArea{id:body;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;selectByMouse:true
                placeholderText:"写下处理要求，不要填写密钥或隐私信息";padding:10
                background:Rectangle{radius:12;color:Theme.paper}}
        }
        Label{Layout.fillWidth:true;wrapMode:Text.Wrap;color:library.error?Theme.warning:Theme.secondary
            text:library.error||"本机保存，不同步   "+body.length+" / 600"}
        RowLayout{
            GlassButton{text:"删除";visible:!!library.original;onClicked:remove.open()}
            Item{Layout.fillWidth:true}
            GlassButton{text:"使用";enabled:!!body.text.trim() && body.length<=600;onClicked:{library.chosen(body.text);library.close()}}
            GlassButton{text:library.original===name.text && !!library.original?"更新并使用":"保存并使用";accent:true;onClicked:{
                if(library.original!==name.text.trim() && backend.assistant.prompts.some(p=>p.name===name.text.trim())){
                    library.error="名称已存在，请从列表中选中后修改";return
                }
                library.error=backend.assistant.savePrompt(name.text,body.text)
                if(!library.error){library.chosen(body.text.trim());library.close()}
            }}
        }
    }
    Dialog{id:remove;parent:Overlay.overlay;anchors.centerIn:parent;modal:true;title:"删除这条提示词？"
        standardButtons:Dialog.Ok|Dialog.Cancel
        onAccepted:{
            library.error=backend.assistant.deletePrompt(library.original)
            if(!library.error)library.showList("")
        }
    }
}
