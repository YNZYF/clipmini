import QtQuick

LazySurface{
    id:slot
    property int lastDays:1
    factory:Component{FocusPanel{days:slot.lastDays}}
    onReleasing:surface=>slot.lastDays=surface.days
}
