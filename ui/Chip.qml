import QtQuick

// Mała plakietka ze statystyką, jak w starym launcherze (ciemne tło, zaokrąglone rogi)
Rectangle {
    id: chip
    property string label: ""

    visible: label !== ""
    implicitWidth: chipText.implicitWidth + 16
    implicitHeight: 22
    radius: 4
    color: backend.pal["#333333"]

    Text {
        id: chipText
        anchors.centerIn: parent
        text: chip.label
        color: backend.pal["#dddddd"]
        font.pixelSize: 12
    }
}
