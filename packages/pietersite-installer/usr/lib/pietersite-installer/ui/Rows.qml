import QtQuick
// A console-style list. The selected row is one solid bar that runs off the
// screen edge and is cut at the same angle as the slab.
Item {
    id: list
    property var rows: []        // [{t: title, d: detail, off: bool}]
    property int at: 0
    property real rowH: 104
    signal chosen(int i)
    onRowsChanged: at = Math.max(0, Math.min(at, rows.length - 1))
    function key(k) {
        if (k === Qt.Key_Down && at < rows.length - 1) at++
        else if (k === Qt.Key_Up && at > 0) at--
        else if (k === Qt.Key_Return && rows.length && !rows[at].off) chosen(at)
        else return false
        return true
    }
    clip: false
    Flickable {
        id: fl
        x: -slab.margin; width: slab.width; height: parent.height; clip: true
        contentHeight: rows.length * rowH; interactive: contentHeight > height
        property real want: Math.max(0, Math.min(list.at * rowH - height / 2 + rowH / 2, contentHeight - height))
        onWantChanged: contentY = want
        Behavior on contentY { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        Bar { visible: rows.length > 0; y: list.at * rowH; height: rowH; width: slab.edgeAt(list.mapToItem(slab, 0, y - fl.contentY).y)
              Behavior on y { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } } }
        Repeater {
            model: list.rows
            Item {
                required property var modelData; required property int index
                x: slab.margin; y: index * rowH; width: slab.textW; height: rowH; opacity: modelData.off ? .45 : 1
                Column {
                    anchors.verticalCenter: parent.verticalCenter; width: parent.width
                    Text { text: modelData.t; width: parent.width; elide: Text.ElideRight; color: ui.ink; textFormat: Text.PlainText
                           font { family: ui.face; pixelSize: 40; weight: Font.DemiBold } }
                    Text { visible: !!modelData.d; text: modelData.d || ""; width: parent.width; elide: Text.ElideRight; textFormat: Text.PlainText
                           color: index === list.at ? ui.ink : ui.quiet; font { family: ui.face; pixelSize: 27 } }
                }
                TapHandler { onTapped: { list.at = index; if (!modelData.off) list.chosen(index) } }
            }
        }
    }
}
