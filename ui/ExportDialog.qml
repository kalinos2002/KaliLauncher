import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Eksport paczki: wybór formatu. Zapis pliku i praca w tle dzieją się w launcher_qt.py
Popup {
    id: dlg
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    dim: true
    padding: 22
    width: 420
    closePolicy: Popup.CloseOnEscape

    // animacje jak w pozostałych oknach: wjazd od dołu i zjazd przy zamykaniu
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
    property string profile: ""
    property string kind: ""
    property string step: "format"   // "format" albo "extras"
    property var items: []
    property var checked: ({})

    function openFor(name) {
        profile = name
        step = "format"
        open()
    }

    function chooseKind(k) {
        kind = k
        items = JSON.parse(backend.profileItems(profile))
        checked = ({})
        step = "extras"
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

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
                text: backend.tr("exp.title")
                color: "#ffffff"
                font.pixelSize: 17
                font.bold: true
                Layout.fillWidth: true
            }
            Label {
                text: dlg.profile
                color: backend.pal["#888888"]
                font.pixelSize: 12
                elide: Text.ElideRight
                Layout.maximumWidth: 160
            }
        }

        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 12
            color: backend.pal["#888888"]
            text: backend.tr("exp.help")
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8
            visible: dlg.step === "format"

            AccentButton {
                Layout.fillWidth: true
                text: backend.tr("exp.own")
                onClicked: dlg.chooseKind("own")
            }
            AccentButton {
                Layout.fillWidth: true
                text: backend.tr("exp.modrinth")
                onClicked: dlg.chooseKind("modrinth")
            }
            AccentButton {
                Layout.fillWidth: true
                text: backend.tr("exp.curseforge")
                onClicked: dlg.chooseKind("curseforge")
            }
        }

        // krok 2: dodatkowe pliki i foldery poza domyślnymi (config jest zawsze)
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            visible: dlg.step === "extras"

            Label {
                Layout.fillWidth: true
                text: backend.tr("exp.pick")
                color: backend.pal["#eeeeee"]
                font.pixelSize: 13
                font.bold: true
            }
            Label {
                Layout.fillWidth: true
                text: backend.tr("exp.pickHelp")
                color: backend.pal["#888888"]
                font.pixelSize: 11
                wrapMode: Text.Wrap
            }
            Flickable {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(260, contentHeight)
                contentHeight: boxes.implicitHeight
                clip: true
                ColumnLayout {
                    id: boxes
                    width: parent.width
                    spacing: 2
                    Repeater {
                        model: dlg.items
                        delegate: CheckBox {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.name + (modelData.isDir ? "/" : "")
                            checked: !!dlg.checked[modelData.name]
                            onToggled: {
                                var c = Object.assign({}, dlg.checked)
                                c[modelData.name] = checked
                                dlg.checked = c
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 8
                AccentButton {
                    text: backend.tr("tgt.back")
                    fill: backend.pal["#2e2e2e"]
                    Layout.preferredWidth: 96
                    onClicked: dlg.step = "format"
                }
                Item { Layout.fillWidth: true }
                AccentButton {
                    text: backend.tr("exp.doExport")
                    fill: dlg.accent
                    Layout.preferredWidth: 130
                    onClicked: {
                        var picked = Object.keys(dlg.checked).filter(function (k) { return dlg.checked[k] })
                        backend.exportProfileWith(dlg.profile, dlg.kind, JSON.stringify(picked))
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
