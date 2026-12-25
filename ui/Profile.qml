import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    spacing: 10
    readonly property color accent: backend.accent[0]
    property var picked: ({})   // zaznaczone pid -> true
    property bool armed: false  // potwierdzenie usuwania, jak w Tk

    function count() { return Object.keys(picked).length }

    // potwierdzenie usuwania profilu (jak w Tk: „Usunąć … razem ze światami?”)
    Dialog {
        id: confirmDelete
        parent: Overlay.overlay
        property real slide: 0    // przesunięcie przy zamykaniu: okno zjeżdża w dół
        x: Overlay.overlay ? (Overlay.overlay.width - width) / 2 : 0
        y: Overlay.overlay ? (Overlay.overlay.height - height) / 2 + slide : 0
        modal: true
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
        title: backend.tr("menu.delete")
        standardButtons: Dialog.Yes | Dialog.No
        Label {
            text: backend.tr("menu.deleteAsk").replace("{name}", backend.currentName)
            color: backend.pal.text
        }
        onAccepted: backend.deleteProfile(backend.currentName)
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8

        AccentButton { text: backend.tr("p.back"); onClicked: backend.home() }
        Label {
            text: backend.currentName + "   |   " + backend.currentMc
            color: backend.pal.text
            font.pixelSize: 18
            font.bold: true
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        AccentButton { text: backend.tr("common.play"); onClicked: backend.play(backend.currentName) }
        AccentButton { text: backend.tr("p.addMods"); onClicked: backend.openBrowser("profile", backend.currentName) }
        AccentButton { text: backend.tr("p.importJar"); onClicked: backend.importJars() }
        AccentButton { text: backend.tr("p.check"); onClicked: backend.checkUpdates() }
        AccentButton { text: backend.tr("p.update"); onClicked: backend.updateMods() }
        AccentButton {
            text: "⋮"
            Layout.preferredWidth: 40
            onClicked: menu.popup()
            Menu {
                id: menu
                width: 210
                padding: 4
                background: Rectangle {
                    color: backend.pal.card
                    radius: 6
                    border.color: root.accent
                    border.width: 1
                }

                // jedna, zwarta pozycja menu w kolorach launchera
                component Item2: MenuItem {
                    id: mi
                    implicitHeight: 30
                    contentItem: Text {
                        text: mi.text
                        color: mi.highlighted ? root.accent : backend.pal.text
                        font.pixelSize: 13
                        verticalAlignment: Text.AlignVCenter
                        leftPadding: 10
                    }
                    background: Rectangle {
                        color: mi.highlighted ? backend.pal["#333333"] : "transparent"
                        radius: 4
                    }
                }

                Item2 { text: backend.tr("menu.openFolder"); onTriggered: backend.openFolder(backend.currentName) }
                Item2 { text: backend.tr("menu.openVscode"); visible: backend.hasVscode; height: visible ? implicitHeight : 0
                        onTriggered: backend.openInCode(backend.currentName) }
                Item2 { text: backend.tr("menu.export"); onTriggered: backend.openExport(backend.currentName) }
                Item2 { text: backend.tr("menu.changeIcon"); onTriggered: backend.changeIcon(backend.currentName) }
                Item2 { text: backend.tr("nav.settings"); onTriggered: backend.openProfileDialog("edit", backend.currentName) }
                MenuSeparator { padding: 2 }
                Item2 { text: backend.tr("menu.delete"); onTriggered: confirmDelete.open() }
            }
        }
    }

    // zakładki jak w CurseForge App: liczba pozycji w każdej kategorii
    property int tab: 0
    readonly property var tabKeys: ["mods", "datapacks", "resourcepacks", "shaderpacks", "saves"]
    readonly property var tabLabels: [backend.tr("p.tabMods"), backend.tr("p.tabData"), backend.tr("p.tabRes"), backend.tr("p.tabShaders"), backend.tr("p.tabWorlds")]
    function tabCount(i) {
        if (i === 0) return backend.mods.length
        var a = backend.assets[tabKeys[i]]
        return a ? a.length : 0
    }
    Component.onCompleted: backend.loadAssets()

    Row {
        Layout.fillWidth: true
        spacing: 0
        Repeater {
            model: root.tabKeys.length
            delegate: Item {
                required property int index
                width: tabLbl.implicitWidth + 30
                height: 32
                Text {
                    id: tabLbl
                    anchors.centerIn: parent
                    text: root.tabLabels[index] + " (" + root.tabCount(index) + ")"
                    color: root.tab === index ? root.accent : backend.pal["#999999"]
                    font.pixelSize: 13
                }
                Rectangle {
                    visible: index < root.tabKeys.length - 1
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: 1
                    height: 16
                    color: backend.pal["#333333"]
                }
                MouseArea { anchors.fill: parent; onClicked: root.tab = index }
            }
        }
    }

    // nagłówki kolumn modów: zaznacz wszystkie i sortowanie (nazwa, akcja, włączony)
    property string sortKey: "name"
    property bool sortDesc: false
    function sortedMods() {
        var arr = backend.mods.slice()
        var k = root.sortKey
        var d = root.sortDesc ? -1 : 1
        arr.sort((a, b) => {
            var x, y
            if (k === "name") { x = a.title.toLowerCase(); y = b.title.toLowerCase() }
            else if (k === "action") { x = a.update ? 0 : (a.present ? 1 : 2); y = b.update ? 0 : (b.present ? 1 : 2) }
            else { x = a.enabled ? 0 : 1; y = b.enabled ? 0 : 1 }
            return x < y ? -d : (x > y ? d : 0)
        })
        return arr
    }
    function sortBy(key) {
        if (root.sortKey === key) root.sortDesc = !root.sortDesc
        else { root.sortKey = key; root.sortDesc = false }
    }
    component SortHead: Label {
        property string key: ""
        color: root.sortKey === key ? root.accent : backend.pal["#999999"]
        font.pixelSize: 12
        font.bold: root.sortKey === key
        text: key === "name" ? backend.tr("p.sortName") : (key === "action" ? backend.tr("p.sortAction") : backend.tr("p.sortEnabled"))
            + (root.sortKey === key ? (root.sortDesc ? "  ▼" : "  ▲") : "")
        MouseArea { anchors.fill: parent; onClicked: root.sortBy(parent.key) }
    }

    RowLayout {
        visible: root.tab === 0
        Layout.fillWidth: true
        Layout.leftMargin: 8
        Layout.rightMargin: 8
        spacing: 10
        SmallCheck {
            checked: root.count() > 0 && root.count() === backend.mods.length
            onToggled: {
                var p = {}
                if (checked) backend.mods.forEach(m => { p[m.pid] = true })
                root.picked = p
                root.armed = false
            }
        }
        Item { Layout.preferredWidth: 40 }
        SortHead { key: "name"; Layout.fillWidth: true }
        SortHead { key: "action"; Layout.preferredWidth: 150 }
        SortHead { key: "enabled"; Layout.preferredWidth: 70 }
        Item { Layout.preferredWidth: 40 }
    }

    ListView {
        id: list
        visible: root.tab === 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 3
        model: root.sortedMods()
        boundsBehavior: Flickable.StopAtBounds

        // kółko przewija płynnie i szybciej niż domyślnie
        interactive: false
        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: (event) => {
                var delta = event.angleDelta.y !== 0 ? event.angleDelta.y : event.pixelDelta.y
                var top = Math.max(0, Math.min(list.contentHeight - list.height, (wheelAnim.running ? wheelAnim.to : list.contentY) - delta * 1.2))
                wheelAnim.to = top
                wheelAnim.restart()
            }
        }
        NumberAnimation {
            id: wheelAnim
            target: list
            property: "contentY"
            duration: 260
            easing.type: Easing.OutCubic
        }
        reuseItems: true          // wiersze są przerabiane zamiast tworzone od nowa przy przewijaniu
        cacheBuffer: 800          // zapas wierszy poza ekranem, mniej dorysowywania przy szybkim scrollu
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

        delegate: Rectangle {
            required property var modelData
            width: list.width - 12
            height: 64
            color: backend.pal.card
            radius: 6

            RowLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 10

                SmallCheck {
                    checked: root.picked[modelData.pid] === true
                    onToggled: {
                        var p = Object.assign({}, root.picked)
                        if (checked) p[modelData.pid] = true
                        else delete p[modelData.pid]
                        root.picked = p
                        root.armed = false
                    }
                }

                Rectangle {
                    Layout.preferredWidth: 40
                    Layout.preferredHeight: 40
                    radius: 4
                    color: backend.pal["#333"]
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: modelData.icon
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        cache: true
                        visible: modelData.icon !== ""
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: modelData.icon === ""
                        text: modelData.title.charAt(0).toUpperCase()
                        color: "#ffd9c7"
                        font.pixelSize: 20
                        font.bold: true
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label {
                        text: modelData.title
                        color: backend.pal.text
                        font.bold: true
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Label {
                        text: modelData.file + (modelData.number !== "" ? "   " + modelData.number : "")
                        color: backend.pal["#999"]
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }

                Label {
                    Layout.preferredWidth: 150
                    text: modelData.update ? backend.tr("p.updateAvail") : (modelData.present ? backend.tr("p.downloaded") : backend.tr("p.missing"))
                    color: modelData.update ? "#ffb74d" : (modelData.present ? "#7ddc8a" : "#ff8080")
                    font.pixelSize: 12
                    font.underline: modelData.update === true
                    MouseArea {
                        anchors.fill: parent
                        enabled: modelData.update === true
                        onClicked: backend.updateMod(modelData.pid)
                    }
                }

                Switch {
                    id: sw
                    checked: modelData.enabled
                    // najpierw animacja przełącznika, dopiero potem odświeżenie listy
                    onToggled: later.restart()
                    Timer {
                        id: later
                        interval: 160
                        onTriggered: backend.toggle(modelData.pid)
                    }
                    indicator: Rectangle {
                        implicitWidth: 44
                        implicitHeight: 24
                        radius: 12
                        x: sw.leftPadding
                        y: sw.height / 2 - height / 2
                        color: sw.checked ? root.accent : backend.pal["#4a4a4a"]
                        Behavior on color { ColorAnimation { duration: 150 } }
                        Rectangle {
                            width: 18
                            height: 18
                            radius: 9
                            y: 3
                            x: sw.checked ? parent.width - width - 3 : 3
                            color: "#ffffff"
                            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                        }
                    }
                }

                AccentButton {
                    Layout.preferredWidth: 40
                    text: "🗑"
                    onClicked: {
                        root.picked = { [modelData.pid]: true }
                        root.armed = true
                    }
                }
            }
        }
    }

    // listy zasobów: datapacki, resourcepacki, shadery, światy (z usuwaniem na dwa kliknięcia)
    ListView {
        id: assetList
        visible: root.tab > 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 3
        model: root.tab > 0 ? (backend.assets[root.tabKeys[root.tab]] || []) : []
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        delegate: Rectangle {
            required property var modelData
            width: assetList.width - 12
            height: 44
            radius: 6
            color: backend.pal.card
            RowLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 10
                Label {
                    text: modelData.file
                    color: backend.pal.text
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Label {
                    text: modelData.size
                    color: backend.pal["#888888"]
                    font.pixelSize: 12
                }
                AccentButton {
                    id: delBtn
                    property bool armed: false
                    implicitHeight: 28
                    Layout.preferredWidth: 110
                    fill: armed ? "#b3261e" : backend.pal["#2e2e2e"]
                    text: armed ? backend.tr("p.sure") : backend.tr("common.delete")
                    onClicked: {
                        if (!armed) { armed = true; armTimer.restart() }
                        else backend.deleteAsset(root.tabKeys[root.tab], modelData.file)
                    }
                    Timer {
                        id: armTimer
                        interval: 3000
                        onTriggered: delBtn.armed = false
                    }
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        visible: root.count() > 0
        Label { text: backend.tr("p.selected").replace("{n}", root.count()); color: backend.pal.text }
        Item { Layout.fillWidth: true }
        AccentButton {
            text: root.armed ? backend.tr("p.sureCount").replace("{n}", root.count()) : backend.tr("p.deleteCount").replace("{n}", root.count())
            palette.buttonText: root.armed ? "#fff" : backend.pal.text
            background: Rectangle { radius: 4; color: root.armed ? "#b3261e" : root.accent }
            onClicked: {
                if (!root.armed) {
                    root.armed = true
                } else {
                    backend.removeMods(JSON.stringify(Object.keys(root.picked)))
                    root.picked = ({})
                    root.armed = false
                }
            }
        }
        AccentButton { text: "✕"; onClicked: { root.picked = ({}); root.armed = false } }
    }
}
