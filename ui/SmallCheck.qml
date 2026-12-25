import QtQuick
import QtQuick.Controls

// Wspólny checkbox w launcherze: zaokrąglony wskaźnik 14 px w kolorze motywu
CheckBox {
    id: cb
    font.pixelSize: 12
    palette.windowText: backend.pal["#dddddd"]

    indicator: Rectangle {
        implicitWidth: 14
        implicitHeight: 14
        x: cb.leftPadding
        y: cb.height / 2 - height / 2
        radius: 7
        color: cb.checked ? backend.accent[0] : backend.pal["#242424"]
        border.color: cb.checked ? backend.accent[0] : backend.pal["#444444"]
        border.width: 1
        Text {
            anchors.centerIn: parent
            visible: cb.checked
            text: "✓"
            color: "#ffffff"
            font.pixelSize: 8
            font.bold: true
        }
    }
}
