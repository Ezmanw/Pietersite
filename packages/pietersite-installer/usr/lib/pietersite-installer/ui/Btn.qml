import QtQuick
// A face button, like the ones on the handheld. It has a little depth and
// goes down when the real one does.
Item {
    id: btn
    property string letter; property bool down: false; property real size: 54
    width: size; height: size + 5
    Rectangle { y: 5; width: size; height: size; radius: size / 2; color: "#7d8797" }
    Rectangle {
        y: btn.down ? 4 : 0; width: size; height: size; radius: size / 2
        gradient: Gradient { GradientStop { position: 0; color: "#ffffff" } GradientStop { position: 1; color: "#dcdfe4" } }
        // Centre the letter's own shape, not the box the font puts it in.
        TextMetrics { id: tm; font: glyph.font; text: btn.letter }
        Text { id: glyph; text: btn.letter; color: "#0a101c"; font { family: ui.face; pixelSize: btn.size * .62; weight: Font.Black }
            x: btn.size / 2 - tm.tightBoundingRect.x - tm.tightBoundingRect.width / 2
            y: btn.size / 2 - baselineOffset - tm.tightBoundingRect.y - tm.tightBoundingRect.height / 2 }
    }
}
