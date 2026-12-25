import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1180
    height: 700
    visible: true
    title: "KaliLauncher"
    color: backend.pal.window
    flags: Qt.Window | Qt.FramelessWindowHint

    // własny pasek tytułu zamiast systemowego
    header: Rectangle {
        height: 38
        color: backend.pal.header
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.accent; opacity: 0.6 }

        // przeciąganie okna: pusty obszar paska, dwuklik = maksymalizacja
        MouseArea {
            anchors.fill: parent
            onPressed: win.startSystemMove()
            onDoubleClicked: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized()
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            spacing: 8
            Image {
                source: "app_icon.png"
                Layout.preferredWidth: 18
                Layout.preferredHeight: 18
                fillMode: Image.PreserveAspectFit
            }
            Label {
                text: "KaliLauncher"
                color: backend.pal.text
                font.pixelSize: 13
                font.bold: true
            }
            Item { Layout.fillWidth: true }

            // przyciski okna
            Repeater {
                model: [ "min", "max", "close" ]
                delegate: Rectangle {
                    required property string modelData
                    required property int index
                    Layout.preferredWidth: 46
                    Layout.fillHeight: true
                    color: btnArea.containsMouse ? (modelData === "close" ? "#c42b1c" : backend.pal["#2c2c2c"]) : "transparent"

                    // min: kreska
                    Rectangle {
                        visible: modelData === "min"
                        anchors.centerIn: parent
                        width: 10; height: 1; color: backend.pal.text
                    }
                    // max: kwadrat (albo dwa, gdy okno już jest zmaksymalizowane)
                    Rectangle {
                        visible: modelData === "max"
                        anchors.centerIn: parent
                        width: 10; height: 10; color: "transparent"
                        border.color: backend.pal.text; border.width: 1
                    }
                    // close: krzyżyk
                    Rectangle {
                        visible: modelData === "close"
                        anchors.centerIn: parent
                        width: 13; height: 1; color: backend.pal.text; rotation: 45
                    }
                    Rectangle {
                        visible: modelData === "close"
                        anchors.centerIn: parent
                        width: 13; height: 1; color: backend.pal.text; rotation: -45
                    }

                    MouseArea {
                        id: btnArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: {
                            if (modelData === "min") win.showMinimized()
                            else if (modelData === "max") win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized()
                            else win.close()
                        }
                    }
                }
            }
        }
    }

    // czcionka dla całego interfejsu (okna dziedziczą ją po oknie głównym); Medium jest czytelniejsze na ciemnym tle
    font.family: "Segoe UI"
    font.weight: Font.Medium

    readonly property color accent: backend.accent[0]
    readonly property color hover: backend.accent[1]

    // dialog nowego profilu i edycji; otwierany z menu lewego panelu i z ustawień profilu
    ProfileDialog { id: profDlg }
    SettingsDialog { id: setDlg }
    ExportDialog { id: expDlg }
    Connections {
        target: backend
        function onExportRequested(name) { expDlg.openFor(name) }
    }
    Connections {
        target: backend
        function onProfileDialogRequested(mode, name) { profDlg.openFor(mode, name) }
    }

    // poświata enchantu: kilka dużych, skośnych pasów w kolorze motywu, które przesuwają się
    // po całym oknie i nachodzą na siebie; każdy ma losowy kąt, pozycję i prędkość
    // (wyłączenie w ustawieniach, zmiana wymaga restartu)
    // własne tło z ustawień (rozmyte i lekko powiększone); zamiast niego nie ma ambientu
    Image {
        anchors.fill: parent
        source: backend.bgImage
        visible: backend.bgMode === "image" && source !== ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: false
        z: -2
    }

    Item {
        id: glintLayer
        anchors.fill: parent
        visible: backend.glintOn && backend.bgMode !== "image"
        clip: true
        z: -1          // pod zawartością: efekt widać tylko na tle, nie na kafelkach i przyciskach

        Repeater {
            model: 4
            Canvas {
                id: band
                readonly property real bandW: win.width * (0.30 + Math.random() * 0.25)
                width: bandW
                height: win.height * 2.4
                transformOrigin: Item.Center
                rotation: (Math.random() < 0.5 ? -1 : 1) * (15 + Math.random() * 30)
                // pas rysowany jako elipsa z gradientem radialnym: miękkie krawędzie ze wszystkich stron
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.clearRect(0, 0, width, height)
                    var c = win.accent
                    var rgb = Math.round(c.r * 255) + ", " + Math.round(c.g * 255) + ", " + Math.round(c.b * 255)
                    var R = width / 2
                    ctx.save()
                    ctx.translate(width / 2, height / 2)
                    ctx.scale(1, height / width)
                    var g = ctx.createRadialGradient(0, 0, 0, 0, 0, R)
                    g.addColorStop(0.0, "rgba(" + rgb + ", 0.07)")
                    g.addColorStop(0.5, "rgba(" + rgb + ", 0.04)")
                    g.addColorStop(1.0, "rgba(" + rgb + ", 0)")
                    ctx.fillStyle = g
                    ctx.fillRect(-R, -R, 2 * R, 2 * R)
                    ctx.restore()
                }
                Component.onCompleted: requestPaint()
                // po zmianie koloru w ustawieniach poświata ma od razu nowy odcień
                Connections {
                    target: backend
                    function onThemeChanged() { band.requestPaint() }
                }
                // punkty skrajne ruchu pasa (losowe) i jego czasy przejścia
                readonly property real x0: Math.random() * win.width - bandW * 0.5
                readonly property real x1: Math.random() * win.width - bandW * 0.5
                readonly property real y0: -win.height * 0.8 + Math.random() * win.height * 0.4
                readonly property real y1: win.height * 0.3 - Math.random() * win.height * 0.4
                readonly property real durX: 7000 + Math.random() * 8000
                readonly property real durY: 9000 + Math.random() * 10000
                x: x0
                y: y0
                // ruch tam i z powrotem: bez skoków na krawędziach pętli
                SequentialAnimation on x {
                    loops: Animation.Infinite
                    NumberAnimation { from: band.x0; to: band.x1; duration: band.durX; easing.type: Easing.InOutSine }
                    NumberAnimation { from: band.x1; to: band.x0; duration: band.durX; easing.type: Easing.InOutSine }
                }
                SequentialAnimation on y {
                    loops: Animation.Infinite
                    NumberAnimation { from: band.y0; to: band.y1; duration: band.durY; easing.type: Easing.InOutSine }
                    NumberAnimation { from: band.y1; to: band.y0; duration: band.durY; easing.type: Easing.InOutSine }
                }
            }
        }
    }

    // ciemna paleta dla wszystkich standardowych kontrolek
    palette.window: backend.pal.window
    palette.base: backend.pal.card
    palette.button: win.accent
    palette.buttonText: "#ffffff"
    palette.text: backend.pal.text
    palette.highlight: win.accent

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // lewe menu
        Rectangle {
            Layout.preferredWidth: 190
            Layout.fillHeight: true
            color: backend.pal.side

            ColumnLayout {
                anchors.fill: parent
                anchors.topMargin: 18
                spacing: 0

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.bottomMargin: 14
                    spacing: 8
                    Image {
                        source: "app_icon.png"
                        sourceSize.width: 36
                        sourceSize.height: 36
                        Layout.preferredWidth: 36
                        Layout.preferredHeight: 36
                        smooth: false   // pixel art: bez rozmycia
                        fillMode: Image.PreserveAspectFit
                    }
                    Label {
                        text: "KaliLauncher"
                        color: win.accent
                        font.pixelSize: 17
                        font.bold: true
                    }
                }
                Repeater {
                    model: [
                        { kind: "home", key: "nav.home" },
                        { kind: "browse", key: "nav.browse" },
                        { kind: "import", key: "nav.import" },
                        { kind: "refresh", key: "nav.refresh" },
                        { kind: "settings", key: "nav.settings" }
                    ]
                    delegate: ItemDelegate {
                        id: navBtn
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.leftMargin: 14
                        Layout.rightMargin: 14
                        Layout.topMargin: 4
                        Layout.bottomMargin: 4
                        text: backend.tr(modelData.key)
                        font.pixelSize: 14
                        // podświetlenie zależy od otwartego ekranu: Browse w przeglądarce, My profiles w pozostałych
                        readonly property bool active: modelData.key === "nav.home" ? backend.screen !== "browser"
                                                       : (modelData.key === "nav.browse" && backend.screen === "browser")
                        // ten sam wygląd co przycisk „+ New profile”: zaokrąglony, wypełniony kolorem motywu
                        background: Rectangle {
                            radius: 4
                            color: parent.hovered ? win.hover : (parent.active ? win.accent : backend.pal.nav)
                        }
                        contentItem: Item {
                            implicitHeight: 20
                            NavIcon {
                                x: 14
                                anchors.verticalCenter: parent.verticalCenter
                                kind: navBtn.modelData.kind
                                iconColor: backend.pal.navText
                            }
                            Text {
                                x: 14 + 16 + 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: navBtn.text
                                font.pixelSize: 14
                                color: backend.pal.navText
                            }
                        }
                        onClicked: {
                            if (modelData.key === "nav.refresh") backend.refresh()
                            else if (modelData.key === "nav.home") backend.home()
                            else if (modelData.key === "nav.browse") backend.openBrowser("browse", "")
                            else if (modelData.key === "nav.settings") setDlg.openSettings()
                            else if (modelData.key === "nav.import") backend.openImportMenu()
                        }
                    }
                }
                Item { Layout.fillHeight: true }
                AccentButton {
                    id: newBtn
                    Layout.fillWidth: true
                    Layout.margins: 14
                    text: backend.tr("nav.newProfile")
                    palette.buttonText: "#ffffff"
                    contentItem: Item {
                        implicitHeight: 20
                        NavIcon {
                            x: 14
                            anchors.verticalCenter: parent.verticalCenter
                            kind: "plus"
                            iconColor: "#ffffff"
                        }
                        Text {
                            x: 14 + 16 + 10
                            anchors.verticalCenter: parent.verticalCenter
                            text: newBtn.text
                            font.pixelSize: 14
                            color: "#ffffff"
                        }
                    }
                    background: Rectangle { radius: 4; color: win.accent }
                    onClicked: backend.openProfileDialog("new", "")
                }
            }
        }

        // treść
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 10
            spacing: 10

            Loader {
                id: page
                Layout.fillWidth: true
                Layout.fillHeight: true
                source: backend.screen === "profile" ? "Profile.qml" : backend.screen === "missing" ? "MissingScreen.qml" : backend.screen === "browser" ? "BrowserScreen.qml" : "HomeGrid.qml"

                // przy zmianie ekranu nowy wsuwa się z dołu i pojawia się płynnie
                onLoaded: {
                    // przerwana animacja (szybka zmiana ekranu) nie może zostawić ekranu przezroczystego
                    enter.stop()
                    item.opacity = 0
                    item.y = 40
                    enter.start()
                }
                ParallelAnimation {
                    id: enter
                    // zatrzymana animacja zostawia ekran w pełnej widoczności, nie w połowie przejścia
                    onStopped: {
                        if (page.item) { page.item.opacity = 1; page.item.y = 0 }
                    }
                    NumberAnimation { target: page.item; property: "opacity"; from: 0; to: 1
                                      duration: 260; easing.type: Easing.OutCubic }
                    NumberAnimation { target: page.item; property: "y"; from: 40; to: 0
                                      duration: 260; easing.type: Easing.OutCubic }
                }
            }

            DownloadPanel { }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 6
                color: backend.pal["#1e1e1e"]
                border.color: win.accent
                border.width: 1
                Rectangle {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.margins: 6
                    width: 4
                    radius: 2
                    color: win.accent
                }
                Label {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 12
                    verticalAlignment: Text.AlignVCenter
                    text: backend.status
                    color: backend.pal["#f2f2f2"]
                    font.pixelSize: 14
                    elide: Text.ElideRight
                }
            }
        }
    }

    // uchwyty zmiany rozmiaru okna (prawa krawędź, dół, róg)
    MouseArea {
        anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
        width: 6; cursorShape: Qt.SizeHorCursor
        z: 100
        onPressed: win.startSystemResize(Qt.RightEdge)
    }
    MouseArea {
        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
        height: 6; cursorShape: Qt.SizeVerCursor
        z: 100
        onPressed: win.startSystemResize(Qt.BottomEdge)
    }
    MouseArea {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        width: 12; height: 12; cursorShape: Qt.SizeFDiagCursor
        z: 100
        onPressed: win.startSystemResize(Qt.RightEdge | Qt.BottomEdge)
    }
}
