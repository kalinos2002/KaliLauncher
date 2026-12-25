import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Pasek pobierania: aktywne pliki z postępem, zadania w kolejce i anulowanie bieżącego
Rectangle {
    id: panel
    readonly property color accent: backend.accent[0]
    visible: backend.downloads.length > 0 || backend.jobsCount > 0
    Layout.fillWidth: true
    implicitHeight: content.implicitHeight + 20
    radius: 8
    color: backend.pal["#1f1f1f"]
    border.color: backend.pal["#2e2e2e"]
    border.width: 1

    ColumnLayout {
        id: content
        anchors.fill: parent
        anchors.margins: 10
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: backend.tr("dl.queue").replace("{n}", String(Math.max(0, backend.jobsCount - 1)))
                color: backend.pal["#eeeeee"]
                font.bold: true
                font.pixelSize: 12
                Layout.fillWidth: true
            }
            AccentButton {
                text: backend.tr("dl.cancelCurrent")
                fill: backend.pal["#2e2e2e"]
                implicitHeight: 28
                visible: !backend.hasPendingTiles
                onClicked: backend.cancelCurrent()
            }
        }

        Repeater {
            model: backend.downloads
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 3

                Label {
                    text: modelData.name + "   " + modelData.mb.toFixed(1) + " MB"
                    color: backend.pal["#aaaaaa"]
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                ProgressBar {
                    id: bar
                    Layout.fillWidth: true
                    from: 0
                    to: 100
                    value: modelData.pct
                    background: Rectangle {
                        implicitHeight: 6
                        radius: 3
                        color: backend.pal["#333333"]
                    }
                    contentItem: Rectangle {
                        height: 6
                        radius: 3
                        width: bar.visualPosition * bar.width
                        color: panel.accent
                    }
                }
            }
        }
    }
}
