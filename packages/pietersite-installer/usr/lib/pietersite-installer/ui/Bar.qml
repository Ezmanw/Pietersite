import QtQuick
Canvas {
    property color fill: ui.red
    onWidthChanged: requestPaint(); onHeightChanged: requestPaint()
    onPaint: { const c = getContext("2d"); c.reset(); c.fillStyle = fill; c.beginPath()
        c.moveTo(0, 0); c.lineTo(width, 0); c.lineTo(width - height * slab.lean, height); c.lineTo(0, height); c.fill() }
}
