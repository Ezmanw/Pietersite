import QtQuick
// A bar whose right end is cut at the slab's angle. The left end leans too,
// but that part is always off the screen.
Rectangle {
    color: ui.red; antialiasing: true
    transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -slab.lean, 0, 0,  0, 1, 0, 0,  0, 0, 1, 0,  0, 0, 0, 1) }
}
