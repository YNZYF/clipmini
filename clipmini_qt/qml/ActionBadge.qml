import QtQuick

// Shared local SVG: one cached texture per semantic kind, not a Canvas,
// extra Shape tree or per-row animation. The original navigation art keeps
// its own finite semantic hover/click motion.
Image {
    id:badge
    readonly property var localColors:Theme.forWindow(Window.window)
    property string kind:""
    property bool available:true
    readonly property bool ready:status===Image.Ready
    width:20;height:20
    opacity:available?1:.43
    // An inactive page owns no decoded icon reference. Visible badges
    // share the Qt pixmap cache and reload tiny local art on demand.
    readonly property bool miniBadge:badge.localColors===Theme.miniColors&&["ai", "attach", "calendar", "down", "grip", "help", "layout", "moon", "mosaic", "review", "settings", "theme", "up"].includes(kind)
    source:kind&&visible?Qt.resolvedUrl((miniBadge?"mini-icons/":"action-icons/")+kind+".svg"):""
    sourceSize:Qt.size(48,48)
    cache:true;asynchronous:false;smooth:true
    fillMode:Image.PreserveAspectFit
}
