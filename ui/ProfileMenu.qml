import QtQuick
import QtQuick.Controls

// Menu profilu: te same pozycje co ⋮ w widoku profilu.
// Otwiera się prawym przyciskiem na kafelku: openAt(x, y, nazwa).
Item {
    id: root
    width: 0
    height: 0
    property string profile: ""
    readonly property color accent: backend.accent[0]

    function openAt(x, y, name) {
        profile = name
        menu.x = x
        menu.y = y
        menu.open()
    }

    Menu {
        id: menu
        width: 210
        padding: 4
        background: Rectangle {
            color: backend.pal["#242424"]
            radius: 6
            border.color: root.accent
            border.width: 1
        }

        component Item2: MenuItem {
            id: mi
            implicitHeight: 30
            contentItem: Text {
                text: mi.text
                color: mi.highlighted ? root.accent : backend.pal["#eeeeee"]
                font.pixelSize: 13
                verticalAlignment: Text.AlignVCenter
                leftPadding: 10
            }
            background: Rectangle {
                color: mi.highlighted ? backend.pal["#333333"] : "transparent"
                radius: 4
            }
        }

        Item2 { text: backend.tr("menu.openFolder"); onTriggered: backend.openFolder(root.profile) }
        Item2 { text: backend.tr("menu.openVscode"); visible: backend.hasVscode; height: visible ? implicitHeight : 0
                onTriggered: backend.openInCode(root.profile) }
        Item2 { text: backend.tr("menu.export"); onTriggered: backend.openExport(root.profile) }
        Item2 { text: backend.tr("menu.changeIcon"); onTriggered: backend.changeIcon(root.profile) }
        Item2 { text: backend.tr("nav.settings"); onTriggered: backend.openProfileDialog("edit", root.profile) }
        MenuSeparator { padding: 2 }
        Item2 { text: backend.tr("menu.delete"); onTriggered: confirmDelete.open() }
    }

    Dialog {
        id: confirmDelete
        parent: Overlay.overlay
        width: 340
        x: Overlay.overlay ? (Overlay.overlay.width - width) / 2 : 0
        y: Overlay.overlay ? (Overlay.overlay.height - height) / 2 : 0
        modal: true
        title: backend.tr("menu.delete")
        standardButtons: Dialog.Yes | Dialog.No
        palette.window: backend.pal["#181818"]
        palette.text: backend.pal["#eeeeee"]
        Label {
            width: 300
            wrapMode: Text.Wrap
            text: backend.tr("menu.deleteAsk").replace("{name}", root.profile)
            color: backend.pal["#eeeeee"]
        }
        onAccepted: backend.deleteProfile(root.profile)
    }
}
