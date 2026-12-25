import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Ekran brakujących modów profilu: dla każdego moda użytkownik wybiera akcję.
ColumnLayout {
    id: root
    spacing: 12
    readonly property color accent: backend.accent[0]
    property var items: []

    function reload() {
        items = JSON.parse(backend.missingJson(backend.currentName))
    }
    Component.onCompleted: reload()
    Connections {
        target: backend
        function onProfilesChanged() { root.reload() }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 10
        AccentButton {
            text: backend.tr("missing.back")
            fill: backend.pal["#2e2e2e"]
            Layout.preferredWidth: 96
            onClicked: backend.backFromMissing(backend.currentName)
        }
        Label {
            Layout.fillWidth: true
            text: backend.tr("missing.title").replace("{name}", backend.currentName)
            color: backend.pal.text
            font.pixelSize: 16
            font.bold: true
            elide: Text.ElideRight
        }
    }

    Label {
        visible: root.items.length === 0
        text: backend.tr("missing.empty")
        color: backend.pal["#888888"]
        font.pixelSize: 14
    }

    ListView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 8
        model: root.items
        delegate: Rectangle {
            required property var modelData
            width: ListView.view.width
            height: col.implicitHeight + 24
            radius: 8
            color: backend.pal.row
            border.color: backend.pal["#2e2e2e"]

            ColumnLayout {
                id: col
                anchors.fill: parent
                anchors.margins: 12
                spacing: 6
                Label {
                    Layout.fillWidth: true
                    text: modelData.title
                    color: backend.pal.text
                    font.pixelSize: 14
                    font.bold: true
                    elide: Text.ElideRight
                }
                Label {
                    Layout.fillWidth: true
                    text: modelData.file
                    color: backend.pal["#888888"]
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    AccentButton {
                        text: backend.tr("missing.browser")
                        fill: root.accent
                        onClicked: backend.missingAction(backend.currentName, modelData.i, "browser")
                    }
                    AccentButton {
                        text: backend.tr("missing.other")
                        fill: backend.pal["#2e2e2e"]
                        onClicked: backend.missingAction(backend.currentName, modelData.i, "other")
                    }
                    Item { Layout.fillWidth: true }
                    AccentButton {
                        text: backend.tr("missing.skip")
                        fill: backend.pal["#2e2e2e"]
                        onClicked: backend.missingAction(backend.currentName, modelData.i, "skip")
                    }
                }
            }
        }
    }
}
