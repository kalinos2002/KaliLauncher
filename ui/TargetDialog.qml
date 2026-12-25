import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Dodawanie do profilu: tylko profile zgodne z wersją gry (a dla modów także z loaderem)
Popup {
    id: dlg
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    dim: true
    padding: 22
    width: 420
    closePolicy: Popup.CloseOnEscape

    property real slide: 0
    x: Overlay.overlay ? (Overlay.overlay.width - width) / 2 : 0
    y: Overlay.overlay ? (Overlay.overlay.height - height) / 2 + slide : 0
    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "slide"; from: 60; to: 0; duration: 240; easing.type: Easing.OutCubic }
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 240; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition {
        ParallelAnimation {
            NumberAnimation { property: "slide"; to: 60; duration: 220; easing.type: Easing.InCubic }
            NumberAnimation { property: "opacity"; to: 0; duration: 220; easing.type: Easing.InCubic }
        }
    }

    palette.window: backend.pal["#181818"]
    palette.text: backend.pal["#eeeeee"]
    background: Rectangle {
        color: backend.pal["#181818"]
        radius: 10
        border.color: backend.pal["#2e2e2e"]
        border.width: 1
    }

    readonly property color accent: backend.accent[0]
    property var req: ({})

    property string step: "pick"   // "pick": wybór profilu, "name": nazwa nowego profilu

    Connections {
        target: backend
        function onTargetsReady(text) {
            dlg.req = JSON.parse(text)
            dlg.step = "pick"
            dlg.open()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Rectangle {
                Layout.preferredWidth: 4
                Layout.preferredHeight: 22
                radius: 2
                color: dlg.accent
            }
            Label {
                text: backend.tr("tgt.add").replace("{title}", dlg.req.title || "")
                color: "#ffffff"
                font.pixelSize: 16
                font.bold: true
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }

        Label {
            Layout.fillWidth: true
            visible: (dlg.req.error || "") !== ""
            wrapMode: Text.Wrap
            font.pixelSize: 12
            color: "#ff8a80"
            text: backend.tr("tgt.compatError").replace("{error}", dlg.req.error || "")
        }

        // ---- krok 1: wybór ----
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 12
            visible: dlg.step === "pick" && (dlg.req.error || "") === ""

            Label {
                Layout.fillWidth: true
                visible: (dlg.req.installed || []).length > 0
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: "#ffb74d"
                text: backend.tr("tgt.installedIn").replace("{names}", (dlg.req.installed || []).join(", "))
            }

            // już zainstalowany: aktualizacja w tym profilu
            Repeater {
                model: dlg.req.installed || []
                delegate: AccentButton {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: 34
                    fill: dlg.accent
                    text: backend.tr("tgt.updateIn").replace("{name}", modelData)
                    onClicked: {
                        backend.installTo(dlg.req.pid, dlg.req.title, dlg.req.kind, modelData, "", "", "")
                        dlg.close()
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                visible: (dlg.req.installed || []).length === 0 && (dlg.req.profiles || []).length > 0
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: backend.pal["#aaaaaa"]
                text: backend.tr("tgt.pick").replace("{mc}", dlg.req.newMc || "?")
                      + ((dlg.req.mod || false) ? backend.tr("tgt.andLoader").replace("{loader}", dlg.req.newLoader || "?") : "")
            }

            // zgodne profile (tylko gdy mod jeszcze nie jest w żadnym)
            Repeater {
                model: (dlg.req.installed || []).length === 0 ? (dlg.req.profiles || []) : []
                delegate: AccentButton {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: 34
                    fill: backend.pal["#2e2e2e"]
                    text: modelData.name + "   ·   " + modelData.mc + ((dlg.req.mod || false) ? "   ·   " + modelData.loader : "")
                    onClicked: {
                        backend.installTo(dlg.req.pid, dlg.req.title, dlg.req.kind, modelData.name, "", "", "")
                        dlg.close()
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                visible: (dlg.req.installed || []).length === 0 && (dlg.req.profiles || []).length === 0
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: backend.pal["#888888"]
                text: backend.tr("tgt.none")
            }

            AccentButton {
                Layout.fillWidth: true
                implicitHeight: 34
                fill: backend.pal["#2e2e2e"]
                text: backend.tr("tgt.createNew")
                onClicked: {
                    nameField.text = dlg.req.title || ""
                    dlg.step = "name"
                    nameField.forceActiveFocus()
                    nameField.selectAll()
                }
            }
        }

        // ---- krok 2: nazwa nowego profilu ----
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 12
            visible: dlg.step === "name" && (dlg.req.error || "") === ""

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: backend.pal["#aaaaaa"]
                text: backend.tr("tgt.nameNew") + "  ·  " + backend.tr("tgt.newProfile").replace("{mc}", dlg.req.newMc || "?").replace("{rest}", (dlg.req.mod || false) ? ", " + (dlg.req.newLoader || "?") : "")
            }

            TextField {
                id: nameField
                Layout.fillWidth: true
                color: backend.pal["#eeeeee"]
                selectionColor: dlg.accent
                background: Rectangle { color: backend.pal["#242424"]; radius: 4; border.color: backend.pal["#2e2e2e"] }
                onAccepted: createBtn.clicked()
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                AccentButton {
                    text: backend.tr("tgt.back")
                    fill: backend.pal["#2e2e2e"]
                    Layout.preferredWidth: 96
                    onClicked: dlg.step = "pick"
                }
                Item { Layout.fillWidth: true }
                AccentButton {
                    id: createBtn
                    text: backend.tr("tgt.create")
                    fill: dlg.accent
                    Layout.preferredWidth: 110
                    enabled: nameField.text.trim() !== ""
                    onClicked: {
                        backend.installTo(dlg.req.pid, dlg.req.title, dlg.req.kind, "", dlg.req.newMc, dlg.req.newLoader, nameField.text)
                        dlg.close()
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            AccentButton {
                text: backend.tr("common.cancel")
                fill: backend.pal["#2e2e2e"]
                Layout.preferredWidth: 96
                onClicked: dlg.close()
            }
        }
    }
}
