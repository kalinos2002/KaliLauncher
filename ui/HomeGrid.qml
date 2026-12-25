import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    spacing: 10
    readonly property color accent: backend.accent[0]
    readonly property color hover: backend.accent[1]

    Label {
        text: backend.tr("nav.home")
        color: backend.pal.text
        font.pixelSize: 22
        font.bold: true
        Layout.leftMargin: 7
    }

    GridView {
        id: grid
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        cellWidth: 200
        cellHeight: 290
        model: backend.profiles
        reuseItems: true
        cacheBuffer: 800
        boundsBehavior: Flickable.StopAtBounds
        // kółko przewija płynnie i szybciej niż domyślnie
        interactive: false
        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: (event) => {
                var delta = event.angleDelta.y !== 0 ? event.angleDelta.y : event.pixelDelta.y
                wheelAnim.to = Math.max(0, Math.min(grid.contentHeight - grid.height, (wheelAnim.running ? wheelAnim.to : grid.contentY) - delta * 1.2))
                wheelAnim.restart()
            }
        }
        NumberAnimation {
            id: wheelAnim
            target: grid
            property: "contentY"
            duration: 260
            easing.type: Easing.OutCubic
        }
        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AlwaysOn
            width: 10
            contentItem: Rectangle {
                implicitWidth: 6
                radius: 3
                color: parent.pressed || parent.hovered ? backend.accent[0] : backend.pal["#5a5a5a"]
            }
            background: Rectangle { color: "transparent" }
        }

        delegate: Item {
            id: tile
            width: grid.cellWidth
            height: grid.cellHeight

            Rectangle {
                id: card
                anchors.fill: parent
                anchors.margins: 7
                color: backend.pal.card
                radius: 8
                scale: area.containsMouse ? 1.03 : 1.0
                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 6

                    Rectangle {
                        id: cover
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 170
                        Layout.preferredHeight: 170
                        radius: 6
                        color: modelData.icon ? backend.pal.card : "#7a1f1f"
                        clip: true

                        Image {
                            anchors.fill: parent
                            source: modelData.icon
                            fillMode: Image.PreserveAspectCrop
                            cache: false   // po zmianie ikonki kafelek pokazuje nowy plik
                            asynchronous: true
                            visible: modelData.icon !== ""
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: modelData.icon === ""
                            text: modelData.name.charAt(0).toUpperCase()
                            color: "#ffd9c7"
                            font.pixelSize: 56
                            font.bold: true
                        }

                        // kliknięcie w ikonkę: brakujące mody -> ekran akcji, inaczej dialog edycji profilu
                        MouseArea {
                            anchors.fill: parent
                            enabled: modelData.loading !== true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: (modelData.missing || 0) > 0
                                       ? backend.openMissing(modelData.name)
                                       : backend.open(modelData.name)
                        }

                        // brakujące mody: żółta odznaka, kliknięcie otwiera listę do decyzji
                        Rectangle {
                            id: missBadge
                            visible: (modelData.missing || 0) > 0
                            anchors.left: parent.left
                            anchors.bottom: parent.bottom
                            anchors.margins: 6
                            height: 24
                            width: missTxt.implicitWidth + 16
                            radius: 4
                            color: "#e0a800"
                            scale: 1 / card.scale
                            transformOrigin: Item.Center
                            Text {
                                id: missTxt
                                anchors.centerIn: parent
                                text: "! " + modelData.missing
                                color: "#111111"
                                font.pixelSize: 12
                                font.bold: true
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: backend.openMissing(modelData.name)
                            }
                        }

                        // plakietki: wersja i loader (GPU)
                        Row {
                            // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                            scale: 1 / card.scale
                            transformOrigin: Item.Center
                            anchors.top: parent.top
                            anchors.right: parent.right
                            anchors.margins: 6
                            spacing: 6
                            Rectangle {
                                height: 24; radius: 4; color: Qt.rgba(0.2, 0.2, 0.2, 0.6)
                                width: Math.min(verText.implicitWidth + 14, 120)
                                clip: true
                                Text { id: verText; anchors.centerIn: parent; color: "white"; font.bold: true
                                       text: (modelData.pack !== "" && modelData.loading !== true) ? modelData.pack : modelData.mc }
                            }
                            Rectangle {
                                height: 24; width: 22; color: "transparent"
                                Image {
                                    id: loaderImg
                                    x: 1; y: 2
                                    width: 20; height: 20
                                    source: modelData.loaderIcon
                                    visible: modelData.loaderIcon !== ""
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: modelData.loaderIcon === ""
                                    text: modelData.loader === "vanilla" ? "V" : modelData.loader.charAt(0).toUpperCase()
                                    color: modelData.loader === "vanilla" ? "#ffd21f" : "white"
                                    font.bold: true
                                }
                            }
                        }
                    }

                    Label {
                        // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                        scale: 1 / card.scale
                        transformOrigin: Item.Center
                        Layout.fillWidth: true
                        Layout.leftMargin: 4
                        text: "Minecraft " + modelData.mc
                        color: backend.pal["#9a9a9a"]
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }

                    Label {
                        // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                        scale: 1 / card.scale
                        transformOrigin: Item.Center
                        Layout.fillWidth: true
                        Layout.leftMargin: 4
                        text: modelData.name.length <= 20 ? modelData.name : modelData.name.substring(0, 19) + "…"
                        color: backend.pal.text
                        font.bold: true
                        font.pixelSize: 13
                    }

                    Label {
                        // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                        scale: 1 / card.scale
                        transformOrigin: Item.Center
                        id: pendLbl
                        visible: modelData.loading === true
                        property bool tipReady: false
                        Layout.fillWidth: true
                        Layout.leftMargin: 6
                        Layout.rightMargin: 6
                        horizontalAlignment: Text.AlignHCenter
                        text: backend.tr("home.downloading") + "  " + (modelData.pack !== "" ? modelData.pack : modelData.mc)
                        color: "#ffb74d"
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap

                        MouseArea {
                            id: pendHover
                            anchors.fill: parent
                            hoverEnabled: true
                            onContainsMouseChanged: {
                                if (containsMouse) tipTimer.restart()
                                else { tipTimer.stop(); pendLbl.tipReady = false }
                            }
                        }
                        Timer {
                            id: tipTimer
                            interval: 600
                            onTriggered: pendLbl.tipReady = true
                        }
                        ToolTip {
                            id: tipBox
                            parent: pendLbl
                            visible: pendLbl.tipReady && pendLbl.truncated
                            x: (pendLbl.width - width) / 2
                            y: -height - 4
                            text: modelData.pack !== "" ? modelData.pack : modelData.name
                            background: Rectangle {
                                color: Qt.darker(backend.accent[0], 1.35)
                                radius: 4
                            }
                            contentItem: Label {
                                text: tipBox.text
                                color: "#ffffff"
                                font.pixelSize: 12
                                wrapMode: Text.NoWrap
                            }
                        }
                    }
                    Rectangle {
                        // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                        scale: 1 / card.scale
                        transformOrigin: Item.Center
                        visible: modelData.loading === true
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 120
                        Layout.preferredHeight: 6
                        radius: 3
                        color: backend.pal["#333"]
                        Rectangle {
                            width: parent.width * backend.dlProgress
                            height: parent.height
                            radius: 3
                            color: "#2ecc71"
                        }
                    }
                    AccentButton {
                        // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                        scale: 1 / card.scale
                        transformOrigin: Item.Center
                        visible: modelData.loading === true
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 120
                        text: backend.tr("common.cancel")
                        fill: "#b3261e"
                        onClicked: backend.cancelPack(modelData.pid)
                    }
                    RowLayout {
                        // napisy i ikonki: nie powiększane, tylko przesuwane wraz z kartą
                        scale: 1 / card.scale
                        transformOrigin: Item.Center
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 6
                        visible: modelData.loading !== true
                        AccentButton {
                            // profil z brakującymi modami: zamiast Play przycisk akcji (ekran brakujących modów)
                            visible: (modelData.missing || 0) === 0
                            text: backend.tr("common.play")
                            Layout.preferredWidth: 80
                            onClicked: backend.play(modelData.name)
                            background: Rectangle { radius: 4; color: area.containsMouse ? root.hover : root.accent }
                        }
                        AccentButton {
                            visible: (modelData.missing || 0) > 0
                            text: backend.tr("card.action")
                            // ~90% szerokości kafelka (card.scale: karta bywa powiększona przy najechaniu)
                            Layout.preferredWidth: card.width * 0.9 * card.scale
                            fill: "#e0a800"
                            palette.buttonText: "#111111"
                            onClicked: backend.openMissing(modelData.name)
                        }
                        AccentButton {
                            // przy brakujących modach zamiast Edit jest przycisk Akcje
                            visible: (modelData.missing || 0) === 0
                            text: backend.tr("common.edit")
                            Layout.preferredWidth: 60
                            palette.buttonText: "#ffffff"
                            background: Rectangle { radius: 4; color: root.accent }
                            onClicked: backend.open(modelData.name)
                        }
                    }
                }

                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.RightButton
                    onClicked: (mouse) => {
                        if (modelData.loading !== true) pm.openAt(mouse.x, mouse.y, modelData.name)
                    }
                }
                // menu profilu prawym przyciskiem (te same pozycje co ⋮ w widoku profilu)
                ProfileMenu { id: pm }
            }
        }
    }

}
