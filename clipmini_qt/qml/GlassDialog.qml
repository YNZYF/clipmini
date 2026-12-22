import QtQuick
import QtQuick.Controls
Dialog{
    id:dialog
    padding:18
    background:SheetSurface{}
    enter:Transition{
        NumberAnimation{property:"opacity";from:.5;to:1;duration:Theme.motion?100:0}
        NumberAnimation{property:"scale";from:.97;to:1;duration:Theme.motion?150:0;easing.type:Easing.OutCubic}
    }
    palette.windowText:Theme.ink
    palette.text:Theme.ink
    palette.buttonText:Theme.ink
    palette.base:Theme.field
    palette.highlight:Theme.selected
    header:Label{
        visible:!!dialog.title
        text:dialog.title;textFormat:Text.PlainText
        font.pixelSize:17;font.weight:Font.DemiBold;color:Theme.ink
        wrapMode:Text.Wrap;leftPadding:18;rightPadding:18;topPadding:18;bottomPadding:3
    }
    footer:DialogButtonBox{
        visible:count>0
        alignment:Qt.AlignRight
        background:null
        padding:14;topPadding:4;spacing:8
        delegate:GlassButton{
            accent:DialogButtonBox.buttonRole===DialogButtonBox.AcceptRole && !dialog.title.includes("删除")
            destructive:DialogButtonBox.buttonRole===DialogButtonBox.AcceptRole && dialog.title.includes("删除")
            implicitWidth:Math.max(72,contentItem.implicitWidth+24)
        }
    }
    onAboutToShow:{
        let ok=standardButton(Dialog.Ok),cancel=standardButton(Dialog.Cancel)
        if(ok)ok.text=title.includes("删除")?"删除":"确认"
        if(cancel)cancel.text="取消"
    }
}
