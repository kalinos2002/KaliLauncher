import QtQuick
import QtQuick.Controls

// Przycisk w kolorze motywu z zaokrąglonymi rogami
Button {
    id: control
    property color fill: backend.accent[0]
    palette.buttonText: "#ffffff"
    background: Rectangle {
        radius: 6
        color: control.down ? Qt.darker(control.fill, 1.25)
             : control.hovered ? Qt.lighter(control.fill, 1.12)
             : control.fill
    }
}
