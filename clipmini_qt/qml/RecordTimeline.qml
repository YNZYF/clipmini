import QtQuick

// Reuse the editor's already viewport-bounded marks. In particular, don't
// create per-record objects for a long notebook or scan text again on scroll.
Item {
    id:track
    required property var targetEditor
    property color paperColor:"transparent"
    // The retained handle snapshot changes only when actual visible geometry
    // changes. Reuse it so a tab switch or text repaint does not churn the
    // new paint-only delegates.
    readonly property var visibleMarks:targetEditor.handleMarks
    Rectangle{anchors.fill:parent;color:track.paperColor;radius:15}
    Repeater {
        model:track.visibleMarks
        visible:track.targetEditor.visible&&!track.targetEditor.arranging
        delegate:RecordTrackMark{
            required property var modelData
            required property int index
            objectName:"timelineMark"+modelData.num
            x:2;y:modelData.top;width:Math.max(1,track.width-4);height:modelData.span
            inset:track.targetEditor.leftPadding;rowGap:track.targetEditor.entrySpace
            first:modelData.num===1;last:modelData.num===track.targetEditor.offsets.length
            lineTop:index===0&&!first?-rowGap/2:head
            lineEnd:{
                if(index+1<track.visibleMarks.length){
                    let next=track.visibleMarks[index+1]
                    return next.top-modelData.top+Math.min(7,Math.max(3,next.span/4))
                }
                return last?head:height+rowGap/2
            }
            bookmark:track.targetEditor.bookmarkMode
            current:(track.targetEditor.activeFocus&&track.targetEditor.cursorPosition>=modelData.pos&&track.targetEditor.cursorPosition<modelData.end)|| (track.targetEditor.bookmarkMode&&track.targetEditor.activeRail&&track.targetEditor.activeRail.tag==="note"+modelData.num)
        }
    }
}
