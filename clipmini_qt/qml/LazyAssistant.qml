import QtQuick

LazySurface {
    id:slot
    property bool compact:false
    property bool fromClips:false
    property int lastMode:0
    factory:Component{
        AssistantSheet{compact:slot.compact;fromClips:slot.fromClips;selectedMode:slot.lastMode}
    }
    onReleasing:surface=>slot.lastMode=surface.selectedMode
}
