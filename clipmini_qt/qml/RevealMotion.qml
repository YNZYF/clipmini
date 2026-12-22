import QtQuick

// One interruptible timeline. Stopping a previous direction never completes it.
NumberAnimation {
    id: motion
    property real amount: 1
    property bool reducing: !Theme.motion
    property int enterTime: 190
    property int exitTime: 110
    signal arrived(bool shown)
    target: motion
    property: "amount"
    onFinished: arrived(to === 1)
    onReducingChanged: if (reducing && running) {
        stop()
        amount = to
        arrived(to === 1)
    }
    function play(shown, fresh = false) {
        stop()
        if (fresh) amount = 0
        from = amount
        to = shown ? 1 : 0
        if (reducing || from === to) {
            amount = to
            arrived(shown)
            return
        }
        duration = Math.max(55, Math.round((shown ? enterTime : exitTime) * Math.sqrt(Math.abs(to-from))))
        easing.type = shown ? Easing.OutCubic : Easing.InQuad
        start()
    }
}
