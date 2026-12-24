import QtQuick
Item {
    id: win; focus: true
    readonly property real k: Math.min(width / 1920, height / 1200)
    // what we've been told so far
    property var cfg: ({ disk: "", name: "", password: "", timezone: "" })
    property var disk: ({}); property var disks: null; property var wifi: null
    property string ssid: ""; property string area: ""; property var zones: ({})
    property string page: "start"; property var trail: []
    property real done: 0; property string doing: ""; property string trouble: ""; property string wifiNote: ""

    function go(p) { trail = trail.concat([page]); page = p }
    function back() { if (!trail.length || page === "install" || page === "end" || page === "joining") return
                      const t = trail.slice(); page = t.pop(); trail = t }
    function begin() { trail = []; done = 0; doing = "Preparing the drive"; page = "install"; bridge.install(JSON.stringify(cfg)); cfg.password = "" }
    function gb(n) { return n > 9.5e11 ? (n / 1e12).toFixed(n % 1e12 < 5e10 ? 0 : 1) + " TB" : Math.round(n / 1e9) + " GB" }
    function diskName(d) { return d.kind === "sd" ? "SD card" : d.kind === "usb" ? (d.model || "USB drive") : "Internal drive" }

    Connections { target: bridge
        function onDisksReady(j) { win.disks = JSON.parse(j) }
        function onWifiReady(j) { win.wifi = JSON.parse(j) }
        function onWifiJoined(ok) { if (ok) { const t = win.trail.slice(); while (t.length && t[t.length - 1] !== "wifi") t.pop(); win.trail = t; win.page = "disk" }
                                    else { win.wifiNote = "Couldn't join " + win.ssid + ". Check the password and try again."; win.trail = ["start"]; win.page = "wifi" } }
        function onProgress(p, s) { win.done = p; win.doing = s }
        function onFailed(s) { win.trouble = s; win.page = "failed" }
        function onFinished() { win.done = 1; win.page = "end" } }

    property bool aDown: false
    Keys.onPressed: e => {
        e.accepted = true
        const k = e.key === Qt.Key_Enter ? Qt.Key_Return : e.key
        if (k === Qt.Key_Return) { if (e.isAutoRepeat) return; aDown = true }
        if (k === Qt.Key_Escape) { win.back(); return }
        if (body.item && body.item.key) body.item.key(k, e.text)
    }
    Keys.onReleased: e => { if (!e.isAutoRepeat && (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)) aDown = false }

    // ---- the stone
    Image { id: albedo; source: "albedo.png"; visible: false }
    Image { id: fibre; source: "fibre.png"; visible: false }
    ShaderEffect {
        anchors.centerIn: parent; width: Math.max(win.width, win.height * 1.6); height: width / 1.6
        property variant albedo: albedo; property variant fibre: fibre
        property real polish: win.page === "install" || win.page === "failed" ? win.done : 1
        Behavior on polish { enabled: win.page === "install"; NumberAnimation { duration: 700 } }
        // Every page turn tilts the stone a little, and it never sits quite still.
        property real tilt: .55 + win.trail.length * .33
        Behavior on tilt { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        property real sway: 0
        SequentialAnimation on sway { loops: Animation.Infinite
            NumberAnimation { to: .22; duration: 7000; easing.type: Easing.InOutSine }
            NumberAnimation { to: -.22; duration: 7000; easing.type: Easing.InOutSine } }
        property real theta: tilt + sway
        fragmentShader: "stone.frag.qsb"
    }

    Item {
        id: ui; width: win.width / win.k; height: win.height / win.k; scale: win.k; transformOrigin: Item.TopLeft
        readonly property string face: "Overpass"
        readonly property color ink: "#f3f1ee"; readonly property color quiet: "#93a1b8"
        readonly property color red: "#c8202f"; readonly property color blue: "#2c6fd6"; readonly property color key: "#18233a"

        // ---- the slab everything is written on
        Canvas {
            id: slab
            readonly property real lean: .16; readonly property real margin: 110
            readonly property bool open: win.page !== "install" && win.page !== "end"
            readonly property real textW: width - height * lean - margin - 50
            function edgeAt(y) { return width - y * lean }
            width: 1240; height: ui.height; x: open ? 0 : -width - 20
            Behavior on x { NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            onHeightChanged: requestPaint()
            onPaint: { const c = getContext("2d"); c.reset(); c.fillStyle = "#0a101c"; c.beginPath()
                c.moveTo(0, 0); c.lineTo(width, 0); c.lineTo(edgeAt(height), height); c.lineTo(0, height); c.fill() }
            Loader {
                id: body; x: slab.margin; y: 96; width: slab.textW; height: ui.height - 96 - 130
                sourceComponent: ({ start: pStart, wifi: pWifi, wifipass: pWifiPass, joining: pJoining, disk: pDisk, name: pName, password: pPassword,
                    area: pArea, city: pCity, confirm: pConfirm, failed: pFailed })[win.page] || null
            }
            Row {
                x: slab.margin; anchors.bottom: parent.bottom; anchors.bottomMargin: 48; spacing: 44
                Hint { letter: "A"; label: win.page === "confirm" ? "Hold to erase and install" : "Select" }
                Hint { letter: "B"; label: "Back"; visible: win.trail.length > 0 && win.page !== "joining"; onHit: win.back() }
            }
        }

        // ---- while it installs, there is nothing on screen but the stone being polished
        Item {
            anchors.fill: parent; visible: opacity > 0; opacity: win.page === "install" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 500 } }
            Canvas { id: tab; width: 860; height: 300; anchors.bottom: parent.bottom
                onPaint: { const c = getContext("2d"); c.reset(); c.fillStyle = "#0a101c"; c.beginPath(); c.moveTo(0, 0); c.lineTo(width, 0)
                    c.lineTo(width - height * .16, height); c.lineTo(0, height); c.fill() } }
            Text { x: 104; anchors.baseline: parent.bottom; anchors.baselineOffset: -104; text: Math.floor(win.done * 100) + "%"; color: ui.ink
                   font { family: ui.face; pixelSize: 170; weight: Font.Black; features: { "tnum": 1 } } }
            Text { x: 112; anchors.baseline: parent.bottom; anchors.baselineOffset: -46; text: win.doing; color: ui.quiet; font { family: ui.face; pixelSize: 32 } }
        }
        Item {
            anchors.fill: parent; visible: win.page === "end"
            Canvas { width: 1120; height: 420; anchors.bottom: parent.bottom
                onPaint: { const c = getContext("2d"); c.reset(); c.fillStyle = "#0a101c"; c.beginPath(); c.moveTo(0, 0); c.lineTo(width, 0)
                    c.lineTo(width - height * .16, height); c.lineTo(0, height); c.fill() } }
            Text { x: 110; anchors.baseline: parent.bottom; anchors.baselineOffset: -290; text: "It's yours."; color: ui.ink
                   font { family: ui.face; pixelSize: 104; weight: Font.Black } }
            Text { x: 110; anchors.baseline: parent.bottom; anchors.baselineOffset: -222; text: "Restart, then pull out the USB stick when the screen goes dark."; color: ui.quiet
                   font { family: ui.face; pixelSize: 32 } }
            Bar { anchors.bottom: parent.bottom; anchors.bottomMargin: 60; height: 104; width: 1120 - 256 * .16
                Text { x: 110; anchors.verticalCenter: parent.verticalCenter; text: "Restart"; color: ui.ink; font { family: ui.face; pixelSize: 40; weight: Font.DemiBold } }
                TapHandler { onTapped: bridge.restart() } }
            Connections { target: win; function onADownChanged() { if (win.aDown && win.page === "end") bridge.restart() } }
        }
    }

    component Hint: Row {
        property string letter; property string label; signal hit()
        spacing: 16
        Rectangle { width: 46; height: 46; radius: 23; color: "transparent"; border { color: ui.ink; width: 3 }
            Text { anchors.centerIn: parent; text: letter; color: ui.ink; font { family: ui.face; pixelSize: 27; weight: Font.Bold } } }
        Text { anchors.verticalCenter: parent.verticalCenter; text: label; color: ui.ink; font { family: ui.face; pixelSize: 29 } }
        TapHandler { onTapped: hit() }
    }
    component Head: Column {
        property string title; property string sub: ""
        width: slab.textW; spacing: 14
        Text { text: title; width: parent.width; wrapMode: Text.Wrap; color: ui.ink; lineHeight: .95
               font { family: ui.face; pixelSize: 84; weight: Font.Black; letterSpacing: -1.5 } }
        Text { visible: sub !== ""; text: sub; width: parent.width; wrapMode: Text.Wrap; color: ui.quiet; textFormat: Text.PlainText; font { family: ui.face; pixelSize: 32 } }
    }
    component ListPage: Item {
        property alias title: h.title; property alias sub: h.sub; property alias rows: r.rows; property alias at: r.at
        signal chosen(int i)
        function key(k) { return r.key(k) }
        Head { id: h }
        Rows { id: r; y: h.height + 48; width: parent.width; height: parent.height - y; onChosen: i => parent.chosen(i) }
    }
    component TypePage: Item {
        property alias title: h.title; property alias sub: h.sub; property alias text: kb.text; property alias secret: kb.secret; property alias placeholder: kb.placeholder
        signal chosen()
        function key(k, t) { return kb.key(k, t) }
        Head { id: h }
        Typing { id: kb; y: Math.min(h.height + 40, parent.height - height); width: parent.width; onDone: parent.chosen() }
    }

    Component { id: pStart; ListPage {
        title: "Pietersite"; sub: "A gaming system for handhelds, built on Debian. Setting it up takes about ten minutes."
        rows: [{ t: "Install" }, { t: "Turn off" }]
        onChosen: i => { if (i) bridge.shutdown(); else { bridge.findWifi(); bridge.findDisks(); win.go("wifi") } } } }

    Component { id: pWifi; ListPage {
        readonly property var nets: win.wifi ? win.wifi.nets : []
        title: "Get online"; sub: win.wifiNote || (!win.wifi ? "Looking for Wi-Fi\u2026" : win.wifi.online ? "You're already connected." : nets.length ? "Steam needs this later. The install itself works without it." : "No Wi-Fi found. You can carry on without it.")
        rows: nets.map(n => ({ t: n.ssid, d: (n.bars > 65 ? "Strong" : n.bars > 40 ? "Fair" : "Weak") + (n.lock ? "" : ", no password") }))
              .concat([{ t: win.wifi && win.wifi.online ? "Continue" : "Skip for now" }, { t: "Search again" }])
        onChosen: i => { win.wifiNote = ""
            if (i === nets.length) return win.go("disk")
            if (i > nets.length) { win.wifi = null; return bridge.findWifi() }
            win.ssid = nets[i].ssid
            if (nets[i].lock) win.go("wifipass"); else { win.go("joining"); bridge.joinWifi(win.ssid, "") } } } }

    Component { id: pWifiPass; TypePage { title: win.ssid; placeholder: "Wi-Fi password"; secret: true
        onChosen: { win.go("joining"); bridge.joinWifi(win.ssid, text) } } }
    Component { id: pJoining; Item { Head { title: "Joining " + win.ssid; sub: "This can take up to half a minute." } } }

    Component { id: pDisk; ListPage {
        readonly property var ds: win.disks || []
        title: "Where should it go?"; sub: !win.disks ? "Looking for drives\u2026" : ds.length ? "The drive you pick will be erased." : "No drive found to install to."
        rows: ds.map(d => ({ t: win.diskName(d) + ", " + win.gb(d.size), off: !d.fits,
                             d: !d.fits ? "Too small. Pietersite needs 24 GB." : d.windows ? "Windows is on this one" : d.used ? "Has files on it" : "Empty" }))
              .concat([{ t: "Search again" }])
        onChosen: i => { if (i === ds.length) { win.disks = null; return bridge.findDisks() }
                         win.disk = ds[i]; win.cfg.disk = ds[i].path; win.go("name") } } }

    Component { id: pName; TypePage { title: "What's your name?"; placeholder: "Your name"; text: win.cfg.name
        onChosen: { win.cfg.name = text.trim(); if (win.cfg.name) win.go("password") } } }
    Component { id: pPassword; TypePage { title: "Pick a password"; sub: "For installing apps and changing settings. You won't need it to play."; placeholder: "Password"; secret: true
        onChosen: { win.cfg.password = text; win.zones = JSON.parse(bridge.zones()); win.go("area") } } }

    Component { id: pArea; ListPage { title: "Where are you?"; sub: "This sets the clock."
        rows: Object.keys(win.zones).map(z => ({ t: z }))
        onChosen: i => { win.area = Object.keys(win.zones)[i]; win.go("city") } } }
    Component { id: pCity; ListPage { title: "Nearest city"; rows: win.zones[win.area].map(z => ({ t: z.replace(/_/g, " ").replace("/", ", ") }))
        onChosen: i => { win.cfg.timezone = win.area + "/" + win.zones[win.area][i]; win.go("confirm") } } }

    Component { id: pConfirm; Item {
        function key(k) { return false }
        property bool armed: false          // the press that opened this page doesn't count
        property bool touch: false
        readonly property bool holding: (armed && win.aDown) || touch
        Component.onCompleted: armed = !win.aDown
        Connections { target: win; function onADownChanged() { if (!win.aDown) armed = true } }
        Head { id: ch; title: "Erase this drive?"
               sub: win.diskName(win.disk) + ", " + win.gb(win.disk.size) + (win.disk.model && win.disk.kind === "internal" ? " (" + win.disk.model + ")" : "") }
        Text { id: warn; y: ch.height + 44; width: slab.textW; wrapMode: Text.Wrap; color: ui.ink; lineHeight: 1.2; font { family: ui.face; pixelSize: 36 }
               text: win.disk.windows ? "Windows and everything else on this drive will be gone for good, including saves that aren't in the cloud."
                                      : "Everything on this drive will be gone for good." }
        Item {
            id: hold; x: -slab.margin; y: warn.y + warn.height + 60; height: 130; width: slab.edgeAt(y + 96)
            property real fill: 0
            states: State { when: holding; PropertyChanges { target: hold; fill: 1 } }
            transitions: [ Transition { to: ""; NumberAnimation { property: "fill"; duration: 200 } },
                           Transition { from: ""; NumberAnimation { property: "fill"; duration: 2000 } } ]
            onFillChanged: if (fill >= 1) win.begin()
            Bar { anchors.fill: parent; fill: ui.key }
            Item { height: parent.height; width: parent.width * hold.fill; clip: true; Bar { width: hold.width; height: hold.height } }
            Text { x: slab.margin; anchors.verticalCenter: parent.verticalCenter; text: "Hold to erase and install"; color: ui.ink; font { family: ui.face; pixelSize: 42; weight: Font.DemiBold } }
            MouseArea { anchors.fill: parent; onPressed: parent.parent.touch = true; onReleased: parent.parent.touch = false; onCanceled: parent.parent.touch = false }
        } } }

    Component { id: pFailed; ListPage { title: "That didn't work"; sub: win.trouble + "\n\nThe full log is in /var/log/pietersite-install.log."
        rows: [{ t: "Start over" }, { t: "Turn off" }]
        onChosen: i => { if (i) bridge.shutdown(); else { win.trail = []; win.page = "start" } } } }
}
