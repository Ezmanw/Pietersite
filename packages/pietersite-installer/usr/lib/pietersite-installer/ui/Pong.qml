import QtQuick
// Something to do while it installs. The table is the stone, the logo is the
// ball, and the score is ground: every point pushes the border across.
Item {
    id: game
    property string mode: "off"            // off, pick, play, over
    readonly property bool active: mode !== "off"
    property int side: 0                   // 0 = blue (left), 1 = red (right)
    property int dir: 0                    // which way the player is pushing
    property var score: [0, 0]
    property real progress: 0; property string doing: ""; property bool finished: false
    signal sound(string n, real k)        // k: how hard you feel it
    readonly property int goal: 7
    readonly property real strip: 76
    readonly property real floor: height - strip
    readonly property real ph: 220; readonly property real pw: 20; readonly property real inset: 78; readonly property real r: 46

    // moving things
    property var py: [0, 0]; property var pv: [0, 0]; property var glow: [0, 0]
    property real bx: 0; property real by: 0; property real vx: 0; property real vy: 0
    property real wait: 0; property real freeze: 0; property real aim: 0; property real spin: 0; property real shake: 0
    property real born: 1                  // 0 to 1 as the ball appears
    property real last: .5                 // colour of the trail
    property var trail: []; property var rip: [[0,0,9,0],[0,0,9,0],[0,0,9,0],[0,0,9,0]]; property var flood: [0, 0]
    property real finger: -1

    function open() { sound("select", 1); score = [0, 0]; rest(); mode = "pick" }
    function rest() { bx = width / 2; by = floor / 2; clear(); py = [floor / 2, floor / 2]; pv = [0, 0]; glow = [0, 0] }
    function start(s) { side = s; score = [0, 0]; dir = 0; finger = -1; rest(); mode = "play"; sound("select", 1); serve(Math.random() < .5 ? -1 : 1) }
    function serve(d) { bx = width / 2; by = floor * (.35 + .3 * Math.random()); vx = d * 800; vy = (Math.random() - .5) * 640; wait = 1; born = 0; aim = 0; last = .5; clear() }
    function clear() { const t = []; for (let i = 0; i < 8; i++) t.push([bx, by]); trail = t }
    function ripple(x, y, k) { rip = [[x / width, y / height, 0, k]].concat(rip.slice(0, 3)) }
    function key(k, down) {
        if (k === Qt.Key_Up || k === Qt.Key_Down) { const d = k === Qt.Key_Up ? -1 : 1; if (down) { dir = d; finger = -1 } else if (dir === d) dir = 0 }
        if (!down) return
        if (k === Qt.Key_Escape) { if (active) sound("back", 1); mode = "off" }
        else if (mode === "off" && k === Qt.Key_Return) open()
        else if (mode === "pick") {
            if (k === Qt.Key_Left && side) { side = 0; sound("blue", 1) } else if (k === Qt.Key_Right && !side) { side = 1; sound("red", 1) } else if (k === Qt.Key_Return) start(side)
        } else if (mode === "over" && k === Qt.Key_Return) open()
    }
    function step(dt) {
        rip = rip.map(q => [q[0], q[1], q[2] + dt, q[3]])
        flood = flood.map(q => q * Math.exp(-dt * 3.2)); glow = glow.map(q => q * Math.exp(-dt * 6)); shake *= Math.exp(-dt * 9)
        spin += dt * (mode === "play" ? 60 + Math.abs(vx) * .22 : 14)
        if (mode !== "play") return
        if (freeze > 0) { freeze -= dt; return }     // a hit lands for a moment before the ball leaves
        const p = py.slice(), v = pv.slice(), lo = ph / 2 + 14, hi = floor - ph / 2 - 14, me = side, it = 1 - side
        if (finger >= 0) v[me] = Math.max(-2600, Math.min(2600, (finger - p[me]) * 18))
        else v[me] += (dir * 1300 - v[me]) * Math.min(1, dt * 13)
        // The other side only reacts once the ball is coming, and isn't perfect.
        const coming = (it === 0) === (vx < 0), want = coming ? by + aim : floor / 2, top = 560 + 26 * (score[0] + score[1])
        v[it] += (Math.max(-top, Math.min(top, (want - p[it]) * 8)) - v[it]) * Math.min(1, dt * 9)
        for (let i = 0; i < 2; i++) { p[i] += v[i] * dt; if (p[i] < lo) { p[i] = lo; v[i] = 0 } if (p[i] > hi) { p[i] = hi; v[i] = 0 } }
        py = p; pv = v
        if (wait > 0) { wait -= dt; const b = Math.min(1, (1 - wait) / .45); born = 1 - Math.pow(1 - b, 3); if (wait <= 0) ripple(bx, by, .5); return }
        // Small steps, so a fast ball can't jump through a paddle.
        const n = Math.max(1, Math.ceil(Math.max(Math.abs(vx), Math.abs(vy)) * dt / 12))
        for (let i = 0; i < n; i++) {
            bx += vx * dt / n; by += vy * dt / n
            if ((by < r && vy < 0) || (by > floor - r && vy > 0)) { by = by < r ? r : floor - r; vy = -vy; ripple(bx, by < floor / 2 ? 0 : floor, .45); sound("wall", 1) }
            for (let s = 0; s < 2; s++) {
                const face = s === 0 ? inset + pw : width - inset - pw, out = s === 0 ? 1 : -1
                if (vx * out < 0 && (bx - face) * out < r && (bx - face) * out > -pw && Math.abs(by - p[s]) < ph / 2 + r * .6) {
                    const speed = Math.min(2100, Math.hypot(vx, vy) * 1.06), a = (by - p[s]) / (ph / 2 + r * .6) * .95
                    vx = out * speed * Math.cos(a); vy = speed * Math.sin(a) + v[s] * .12; bx = face + out * r
                    aim = (Math.random() - .5) * ph * 1.1; last = s; freeze = .03
                    const g = glow.slice(); g[s] = 1; glow = g; ripple(face, by, .55 + speed / 2100); sound(s ? "red" : "blue", s === side ? .55 + .45 * speed / 2100 : .3); return
                }
            }
        }
        const t = trail; if (Math.hypot(bx - t[0][0], by - t[0][1]) > 34) trail = [[bx, by]].concat(t.slice(0, 7))
        if (bx < -r * 2 || bx > width + r * 2) {
            const won = bx < 0 ? 1 : 0, sc = score.slice(); sc[won]++; score = sc
            flood = won ? [0, 1] : [1, 0]; shake = 1; ripple(won ? 0 : width, by, 1.6)
            if (sc[won] >= goal) { sound("win", 1); mode = "over"; bx = width / 2; by = floor / 2 } else { sound("point", 1); serve(won ? -1 : 1) }
        }
    }
    FrameAnimation { running: game.active; onTriggered: game.step(Math.min(frameTime, .04)) }

    Item {
        id: table; width: parent.width; height: parent.height; visible: opacity > 0; opacity: game.active ? 1 : 0
        x: Math.sin(game.shake * 40) * game.shake * 14
        Behavior on opacity { NumberAnimation { duration: 350 } }
        ShaderEffect {
            x: -20; width: parent.width + 40; height: parent.height
            property variant albedo: stoneAlbedo; property variant fibre: stoneFibre
            property real aspect: width / height
            property real seam: game.mode === "over" ? (game.score[0] > game.score[1] ? 1.2 : -.2) : .5 + (game.score[0] - game.score[1]) * .05
            Behavior on seam { NumberAnimation { duration: 900; easing.type: Easing.OutBack } }
            property real picked: game.mode === "pick" ? (game.side ? 1 : -1) : 0
            Behavior on picked { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            function pt(i) { const q = i === 0 ? [game.bx, game.by] : game.trail[i] || [game.bx, game.by]; return [q[0] / game.width, q[1] / game.height] }
            function two(i) { const a = pt(i), b = pt(i + 1); return Qt.vector4d(a[0], a[1], b[0], b[1]) }
            function vec(q) { return Qt.vector4d(q[0], q[1], q[2], q[3]) }
            property vector4d ball: Qt.vector4d(game.bx / game.width, game.by / game.height, game.mode === "play" ? game.born : .7, game.last)
            property vector4d pads: Qt.vector4d(game.py[0] / game.height, game.py[1] / game.height, game.mode === "play" ? game.glow[0] : -.28, game.mode === "play" ? game.glow[1] : -.28)
            property vector4d r0: vec(game.rip[0]); property vector4d r1: vec(game.rip[1]); property vector4d r2: vec(game.rip[2]); property vector4d r3: vec(game.rip[3])
            property vector4d t01: two(0); property vector4d t23: two(2); property vector4d t45: two(4); property vector4d t67: two(6)
            property vector4d flood: Qt.vector4d(game.flood[0], game.flood[1], 0, 0)
            fragmentShader: "arena.frag.qsb"
        }

        // paddles: lit rods that give a little when they're struck
        Repeater {
            model: 2
            Rectangle {
                required property int index
                readonly property real g: game.glow[index]
                visible: game.mode === "play"; radius: width / 2; width: game.pw + 8 * g; height: game.ph - 26 * g
                x: (index ? game.width - game.inset - game.pw : game.inset) + (index ? 1 : -1) * 13 * g - 4 * g; y: game.py[index] - height / 2
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: index ? "#ff8a5c" : "#2f63c4" } GradientStop { position: .5; color: index ? "#ffe6da" : "#dce9ff" } GradientStop { position: 1; color: index ? "#c4361a" : "#7eabf7" } }
            }
        }
        Item {
            id: puck; visible: game.mode !== "over"; width: size; height: size; x: game.bx - size / 2; y: game.by - size / 2
            property real size: (game.mode === "pick" ? 250 : game.r * 2) * (game.mode === "play" ? game.born : 1)
            Behavior on size { enabled: game.mode === "pick"; NumberAnimation { duration: 250 } }
            Rectangle { anchors.fill: parent; radius: width / 2; color: "#04060b" }
            Image { anchors.centerIn: parent; width: parent.width * .92; height: width; source: "ball.png"; sourceSize: Qt.size(440, 440); smooth: true; mipmap: true; rotation: game.spin }
        }

        // score: seven marks each, cut at the slab's angle
        Repeater {
            model: 2
            Row {
                id: marks; required property int index; visible: game.mode === "play" || game.mode === "over"
                y: 44; spacing: 13; layoutDirection: index ? Qt.LeftToRight : Qt.RightToLeft; x: index ? game.width / 2 + 34 : game.width / 2 - 34 - width
                Repeater {
                    model: game.goal
                    Rectangle {
                        required property int index; readonly property bool won: index < game.score[marks.index]
                        width: 13; height: 40; antialiasing: true; color: won ? (marks.index ? "#ff7a4d" : "#6c9ff5") : "#26ffffff"; scale: won ? 1 : .82
                        Behavior on scale { NumberAnimation { duration: 350; easing.type: Easing.OutBack } } Behavior on color { ColorAnimation { duration: 200 } }
                        transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -.16, 0, 0,  0, 1, 0, 0,  0, 0, 1, 0,  0, 0, 0, 1) }
                    }
                }
            }
        }

        // pick a side
        Item {
            anchors.fill: parent; visible: opacity > 0; opacity: game.mode === "pick" ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 180 } }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: 90; text: "Pick a side"; color: ui.ink; font { family: ui.face; pixelSize: 60; weight: Font.Black; letterSpacing: -1 } }
            Text { id: q; anchors.horizontalCenter: parent.horizontalCenter; y: 170; text: "First to seven"; color: "#b9c3d4"; font { family: ui.face; pixelSize: 32 } }
            Repeater {
                model: ["Blue", "Red"]
                Item {
                    required property string modelData; required property int index; readonly property bool on: game.side === index
                    x: index * game.width / 2; width: game.width / 2; height: game.floor
                    Text { x: (parent.width - width) / 2 + (index ? 70 : -70); anchors.verticalCenter: parent.verticalCenter; text: modelData; color: ui.ink; opacity: parent.on ? 1 : .3; scale: parent.on ? 1 : .8
                           Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack } } Behavior on opacity { NumberAnimation { duration: 200 } }
                           font { family: ui.face; pixelSize: 170; weight: Font.Black; letterSpacing: -4 } }
                    TapHandler { onTapped: game.start(index) }
                }
            }
        }
        // the end
        Item {
            anchors.fill: parent; visible: opacity > 0; opacity: game.mode === "over" ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 500 } }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: game.floor / 2 - 150; text: (game.score[0] > game.score[1] ? "Blue" : "Red") + " takes it"; color: ui.ink; font { family: ui.face; pixelSize: 170; weight: Font.Black; letterSpacing: -4 } }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: game.floor / 2 + 60; text: "Press A to go again"; color: ui.ink; font { family: ui.face; pixelSize: 38 } }
        }
        MouseArea { anchors.fill: parent; enabled: game.mode === "play" || game.mode === "over"
            onPressed: e => { if (game.mode === "over") game.open(); else game.finger = e.y }
            onPositionChanged: e => { game.finger = e.y } }

        // the install carries on underneath
        Rectangle {
            anchors.bottom: parent.bottom; x: -20; width: parent.width + 40; height: game.strip; color: "#070b14"
            Rectangle { width: parent.width * game.progress; height: 4; color: ui.ink }
            Text { x: 90; anchors.verticalCenter: parent.verticalCenter; color: ui.ink; font { family: ui.face; pixelSize: 30; weight: Font.Medium; features: { "tnum": 1 } }
                   text: game.finished ? "Installed. Leave whenever you're ready." : Math.floor(game.progress * 100) + "%  " + game.doing }
            Btn { letter: "B"; size: 42; down: win.bDown; anchors { right: leave.left; rightMargin: 16; verticalCenter: parent.verticalCenter } }
            Text { id: leave; anchors { right: parent.right; rightMargin: 90; verticalCenter: parent.verticalCenter } text: "Leave"; color: ui.ink; font { family: ui.face; pixelSize: 30; weight: Font.Medium } }
            MouseArea { anchors { right: parent.right; top: parent.top; bottom: parent.bottom } width: 300; onClicked: game.key(Qt.Key_Escape, true) }
        }
    }
}
