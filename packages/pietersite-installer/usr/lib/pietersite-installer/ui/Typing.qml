import QtQuick
// On-screen keyboard. Works with the stick, the touchscreen or a real keyboard.
Item {
    id: kb
    property string text: ""
    property bool secret: false
    property bool show: false
    property string placeholder: ""
    property bool shift: false
    property bool sym: false
    property int r: 1
    property int c: 0
    signal done()
    readonly property var letters: [["1","2","3","4","5","6","7","8","9","0"],["q","w","e","r","t","y","u","i","o","p"],
        ["a","s","d","f","g","h","j","k","l","-"],["z","x","c","v","b","n","m",".","_","@"]]
    readonly property var symbols: [["1","2","3","4","5","6","7","8","9","0"],["!","\"","#","$","%","&","'","(",")","*"],
        ["+",",","-",".","/",":",";","<","=",">"],["?","@","[","\\","]","^","_","{","|","}"]]
    readonly property var lastRow: secret ? ["Shift", sym ? "abc" : "#+=", "Space", "Delete", show ? "Hide" : "Show", "Next"]
                                         : ["Shift", sym ? "abc" : "#+=", "Space", "Delete", "Next"]
    readonly property var keys: (sym ? symbols : letters).concat([lastRow])
    readonly property real kw: (slab.textW - 9 * 8) / 10
    function press(k) {
        if (k === "Shift") shift = !shift
        else if (k === "abc" || k === "#+=") sym = !sym
        else if (k === "Delete") text = text.slice(0, -1)
        else if (k === "Show" || k === "Hide") show = !show
        else if (k === "Next") { if (text.length) done() }
        else if (text.length < 64) { text += k === "Space" ? " " : shift ? k.toUpperCase() : k; shift = false }
    }
    function key(k, typed) {
        const n = keys[r].length
        if (k === Qt.Key_Left) c = (c + n - 1) % n
        else if (k === Qt.Key_Right) c = (c + 1) % n
        else if (k === Qt.Key_Up || k === Qt.Key_Down) {
            const x = (c + .5) / n; r = (r + (k === Qt.Key_Up ? 4 : 1)) % 5
            c = Math.min(keys[r].length - 1, Math.floor(x * keys[r].length))
        }
        else if (k === Qt.Key_Backspace) press("Delete")
        else if (k === Qt.Key_Return) { if (typedLast) { typedLast = false; press("Next") } else press(keys[r][c]) }
        else if (typed && typed >= " ") { if (text.length < 64) text += typed; typedLast = true; return true }
        else return false
        if (k !== Qt.Key_Backspace) typedLast = false
        return true
    }
    property bool typedLast: false    // someone is using a real keyboard: Return means Next
    onKeysChanged: c = Math.min(c, keys[r].length - 1)
    height: 640
    Text {
        id: field; width: slab.textW; height: 84; elide: Text.ElideLeft; textFormat: Text.PlainText
        text: kb.text === "" ? kb.placeholder : secret && !show ? "\u25CF".repeat(kb.text.length) : kb.text
        color: kb.text === "" ? ui.quiet : ui.ink; verticalAlignment: Text.AlignVCenter
        font { family: ui.face; pixelSize: secret && !show && kb.text ? 30 : 50; weight: Font.DemiBold }
    }
    Rectangle { y: 86; width: slab.textW; height: 4; color: ui.blue }
    Column {
        y: 124; spacing: 8
        Repeater {
            model: kb.keys
            Row {
                id: line; required property var modelData; required property int index; spacing: 8
                Repeater {
                    model: line.modelData
                    Rectangle {
                        required property string modelData; required property int index
                        readonly property bool on: kb.r === line.index && kb.c === index
                        width: line.index < 4 ? kb.kw : (slab.textW - (line.modelData.length - 1) * 8) / line.modelData.length; height: 88
                        color: on ? ui.red : (modelData === "Shift" && kb.shift) ? ui.blue : ui.key
                        Text { anchors.centerIn: parent; color: ui.ink; textFormat: Text.PlainText
                               text: line.index < 4 && kb.shift ? modelData.toUpperCase() : modelData
                               font { family: ui.face; pixelSize: line.index < 4 ? 38 : 30; weight: Font.DemiBold } }
                        TapHandler { onTapped: { kb.r = line.index; kb.c = index; kb.press(modelData) } }
                    }
                }
            }
        }
    }
}
