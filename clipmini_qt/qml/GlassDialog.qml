import QtQuick
import QtQuick.Controls
Dialog{
    id:dialog
    readonly property var localColors:Theme.forWindow(dialog.parent?dialog.parent.Window.window:null)
    padding:18
    background:SheetSurface{}
    enter:Transition{
        NumberAnimation{property:"opacity";from:.5;to:1;duration:Theme.feedback;easing.type:Easing.BezierSpline;easing.bezierCurve:Theme.enterCurve}
    }
    palette.windowText:dialog.localColors.ink
    palette.text:dialog.localColors.ink
    palette.buttonText:dialog.localColors.ink
    palette.base:dialog.localColors.field
    palette.highlight:dialog.localColors.selected
    header:Label{
        visible:!!dialog.title
        text:dialog.title;textFormat:Text.PlainText
        font.pixelSize:17;font.weight:Font.DemiBold;color:dialog.localColors.ink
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
            implicitWidth:Math.max(82,contentItem.implicitWidth+leftPadding+rightPadding+3)
        }
    }
    onAboutToShow:{
        let ok=standardButton(Dialog.Ok),cancel=standardButton(Dialog.Cancel)
        if(ok)ok.text=title.includes("删除")?"删除":"确认"
        if(cancel)cancel.text="取消"
    }
}
