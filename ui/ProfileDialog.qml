import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Dialog nowego profilu i edycji (odpowiednik ProfileDialog z launcher.py)
Popup {
    id: dlg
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
    dim: true
    padding: 22
    width: 480
    closePolicy: Popup.CloseOnEscape

    // paleta dla standardowych kontrolek: ciemne pola zamiast zielonych przycisków
    palette.window: backend.pal["#181818"]
    palette.base: backend.pal["#242424"]
    palette.button: backend.pal["#242424"]
    palette.buttonText: backend.pal["#eeeeee"]
    palette.text: backend.pal["#eeeeee"]
    palette.highlight: dlg.accent
    palette.highlightedText: "#ffffff"
    palette.placeholderText: backend.pal["#777777"]

    background: Rectangle {
        color: backend.pal["#181818"]
        radius: 10
        border.color: backend.pal["#2e2e2e"]
        border.width: 1
    }

    readonly property color accent: backend.accent[0]
    readonly property int ramCap: backend.ramInfo.cap
    property string mode: "new"        // "new" albo "edit"
    property string editName: ""
    property string errorText: ""
    property bool loadingVersions: false
    property string pendingMc: ""      // wersja gry do wybrania po wczytaniu listy
    property string pendingLver: ""    // wersja loadera do wybrania po wczytaniu listy
    property bool isPack: false        // profil z paczki (CurseForge/Modrinth)
    property bool updatesUnlocked: false

    function openFor(m, name) {
        mode = m
        editName = name
        errorText = ""
        if (m === "edit") {
            var p = backend.profileData(name)
            nameField.text = p.name
            loaderBox.currentIndex = Math.max(0, backend.loaderChoices.indexOf(p.loader))
            pendingMc = p.mc
            pendingLver = p.lver
            ramBox.value = p.ram
            argsField.text = p.args
            fullscreenSw.checked = p.fullscreen
            isPack = p.isPack
            updatesUnlocked = p.updatesUnlocked
        } else {
            nameField.text = ""
            loaderBox.currentIndex = Math.max(0, backend.loaderChoices.indexOf("fabric"))
            pendingMc = ""
            pendingLver = ""
            ramBox.value = backend.ramInfo.rec   // zalecany przydział zamiast stałych 4 GB
            argsField.text = ""
            fullscreenSw.checked = false
            isPack = false
            updatesUnlocked = false
        }
        mcBox.model = []
        lverBox.model = []
        loadingVersions = true
        backend.requestVersions(loaderBox.currentText)
        open()
    }

    function loadLoaderVersions() {
        if (mcBox.currentText !== "")
            backend.requestLoaderVersions(loaderBox.currentText, mcBox.currentText)
    }

    Connections {
        target: backend

        function onVersionsReady(text) {
            var r = JSON.parse(text)
            if (r.loader !== loaderBox.currentText) return   // odpowiedź na stary wybór loadera
            dlg.loadingVersions = false
            if (r.error) dlg.errorText = backend.tr("d.errMc").replace("{error}", r.error)
            var list = r.versions.slice()
            // przy edycji pokazujemy wersję profilu, nawet gdy nie ma jej już na liście
            if (dlg.mode === "edit" && dlg.pendingMc !== "" && list.indexOf(dlg.pendingMc) < 0)
                list.unshift(dlg.pendingMc)
            mcBox.model = list
            var i = list.indexOf(dlg.pendingMc)
            mcBox.currentIndex = i >= 0 ? i : (list.length ? 0 : -1)
            dlg.pendingMc = ""
            dlg.loadLoaderVersions()
        }

        function onLoaderVersionsReady(text) {
            var r = JSON.parse(text)
            if (r.loader !== loaderBox.currentText || r.mc !== mcBox.currentText) return
            if (r.error) dlg.errorText = backend.tr("d.errLoader").replace("{error}", r.error)
            lverBox.model = r.found
            var want = dlg.pendingLver !== "" ? dlg.pendingLver : r.latest
            var j = r.found.indexOf(want)
            lverBox.currentIndex = j >= 0 ? j : -1
            dlg.pendingLver = ""
        }

        function onProfileDone(text) {
            var r = JSON.parse(text)
            if (r.ok) dlg.close()
            else dlg.errorText = r.error
        }
    }

    // ---- kontrolki w jednym stylu ----
    component Field: ComboBox {
        id: combo
        implicitHeight: 36
        font.pixelSize: 13
        contentItem: Text {
            leftPadding: 12
            rightPadding: 30
            text: combo.count === 0 && dlg.loadingVersions && combo.enabled ? backend.tr("home.loading")
                  : combo.count === 0 ? backend.tr("d.noVersions") : combo.displayText
            color: combo.count === 0 ? backend.pal["#777777"] : backend.pal["#eeeeee"]
            font: combo.font
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 6
            color: combo.enabled ? backend.pal["#242424"] : backend.pal["#1d1d1d"]
            border.color: combo.activeFocus || combo.popup.visible ? dlg.accent : backend.pal["#333333"]
            border.width: 1
        }
        indicator: Text {
            x: combo.width - width - 12
            y: (combo.height - height) / 2
            text: "⌄"
            color: backend.pal["#888888"]
            font.pixelSize: 16
        }
        popup: Popup {
            y: combo.height + 2
            width: combo.width
            implicitHeight: Math.min(contentItem.implicitHeight, 260)
            padding: 4
            background: Rectangle { color: backend.pal["#242424"]; radius: 6; border.color: backend.pal["#333333"] }
            contentItem: ListView {
                clip: true
                implicitHeight: contentHeight
                model: combo.popup.visible ? combo.delegateModel : null
                currentIndex: combo.highlightedIndex
                ScrollIndicator.vertical: ScrollIndicator {}
            }
        }
        delegate: ItemDelegate {
            width: combo.width - 8
            height: 30
            contentItem: Text {
                text: modelData
                color: highlighted ? dlg.accent : backend.pal["#eeeeee"]
                font.pixelSize: 13
                verticalAlignment: Text.AlignVCenter
                leftPadding: 8
            }
            background: Rectangle { color: highlighted ? backend.pal["#333333"] : "transparent"; radius: 4 }
            highlighted: combo.highlightedIndex === index
        }
    }

    component Input: TextField {
        implicitHeight: 36
        color: backend.pal["#eeeeee"]
        font.pixelSize: 13
        leftPadding: 12
        background: Rectangle {
            radius: 6
            color: parent.enabled ? backend.pal["#242424"] : backend.pal["#1d1d1d"]
            border.color: parent.activeFocus ? dlg.accent : backend.pal["#333333"]
            border.width: 1
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        // nagłówek
        RowLayout {
            Layout.fillWidth: true
            Layout.bottomMargin: 2
            spacing: 10

            Rectangle {
                Layout.preferredWidth: 4
                Layout.preferredHeight: 22
                radius: 2
                color: dlg.accent
            }
            Label {
                Layout.fillWidth: true
                text: dlg.mode === "new" ? backend.tr("nav.newProfile") : backend.tr("d.titleEdit")
                color: "#ffffff"
                font.pixelSize: 17
                font.bold: true
                elide: Text.ElideRight
            }
            Label {
                visible: dlg.mode === "edit"
                text: dlg.editName
                color: backend.pal["#888888"]
                font.pixelSize: 12
                elide: Text.ElideRight
                Layout.maximumWidth: 180
            }
        }

        // pola formularza: etykieta po lewej, pole po prawej
        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 14
            rowSpacing: 10

            Label { text: backend.tr("d.name"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Input {
                id: nameField
                Layout.fillWidth: true
                placeholderText: backend.tr("d.namePh")
            }

            Label { text: backend.tr("d.loader"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Field {
                id: loaderBox
                Layout.fillWidth: true
                model: backend.loaderChoices
                enabled: dlg.mode === "new"
                onActivated: {
                    mcBox.model = []
                    lverBox.model = []
                    dlg.pendingMc = ""
                    dlg.pendingLver = ""
                    dlg.loadingVersions = true
                    backend.requestVersions(currentText)
                }
            }

            Label { text: backend.tr("d.mcVersion"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Field {
                id: mcBox
                Layout.fillWidth: true
                enabled: dlg.mode === "new"
                onActivated: {
                    lverBox.model = []
                    dlg.pendingLver = ""
                    dlg.loadLoaderVersions()
                }
            }

            Label { text: backend.tr("d.loaderVersion"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Field {
                id: lverBox
                Layout.fillWidth: true
                enabled: loaderBox.currentText !== "vanilla"
            }

            Label { text: backend.tr("d.ram"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            SpinBox {
                id: ramBox
                from: 1
                to: 64
                value: 4
                editable: true
                Layout.fillWidth: true
                font.pixelSize: 13
            }

            Label { text: backend.tr("d.jvmArgs"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Input {
                id: argsField
                Layout.fillWidth: true
                placeholderText: backend.tr("d.argsPh")
            }

            Label { text: backend.tr("d.fullscreen"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Switch {
                    id: fullscreenSw
                    // ten sam przełącznik co przy modach
                    indicator: Rectangle {
                        implicitWidth: 44
                        implicitHeight: 24
                        radius: 12
                        x: fullscreenSw.leftPadding
                        y: fullscreenSw.height / 2 - height / 2
                        color: fullscreenSw.checked ? dlg.accent : backend.pal["#4a4a4a"]
                        Behavior on color { ColorAnimation { duration: 150 } }
                        Rectangle {
                            width: 18
                            height: 18
                            radius: 9
                            y: 3
                            x: fullscreenSw.checked ? parent.width - width - 3 : 3
                            color: "#ffffff"
                            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                        }
                    }
                }
                Label {
                    text: fullscreenSw.checked ? backend.tr("p.on") : backend.tr("p.off")
                    color: backend.pal["#eeeeee"]
                    font.pixelSize: 13
                }
            }

            // aktualizacje modów w paczce: domyślnie zablokowane, odblokowanie pyta o potwierdzenie
            Label {
                visible: dlg.isPack
                text: backend.tr("d.updates")
                color: backend.pal["#aaaaaa"]
                font.pixelSize: 13
            }
            RowLayout {
                visible: dlg.isPack
                Layout.fillWidth: true
                spacing: 12
                Switch {
                    id: updatesSw
                    checked: dlg.updatesUnlocked
                    onClicked: {
                        // okno potwierdzenia jest modalne, więc po powrocie stan już jest znany
                        backend.toggleUpdatesUnlock(dlg.editName)
                        checked = backend.profileData(dlg.editName).updatesUnlocked
                    }
                    indicator: Rectangle {
                        implicitWidth: 44
                        implicitHeight: 24
                        radius: 12
                        x: updatesSw.leftPadding
                        y: updatesSw.height / 2 - height / 2
                        color: updatesSw.checked ? dlg.accent : backend.pal["#4a4a4a"]
                        Behavior on color { ColorAnimation { duration: 150 } }
                        Rectangle {
                            width: 18
                            height: 18
                            radius: 9
                            y: 3
                            x: updatesSw.checked ? parent.width - width - 3 : 3
                            color: "#ffffff"
                            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                        }
                    }
                }
                Label {
                    text: updatesSw.checked ? backend.tr("p.on") : backend.tr("p.off")
                    color: backend.pal["#eeeeee"]
                    font.pixelSize: 13
                }
            }
        }

        // podpowiedź o pamięci komputera
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 12
            text: backend.tr("d.ramInfo").replace("{total}", backend.ramInfo.total).replace("{cap}", dlg.ramCap)
            color: backend.pal["#888888"]
        }
        Label {
            Layout.fillWidth: true
            visible: ramBox.value > dlg.ramCap
            wrapMode: Text.Wrap
            font.pixelSize: 12
            text: backend.tr("d.ramWarn")
            color: "#ffb74d"
        }
        Label {
            Layout.fillWidth: true
            visible: dlg.errorText !== ""
            wrapMode: Text.Wrap
            font.pixelSize: 12
            text: dlg.errorText
            color: "#ff8a80"
        }

        // przyciski
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            spacing: 10

            Item { Layout.fillWidth: true }
            AccentButton {
                text: backend.tr("common.cancel")
                fill: backend.pal["#2e2e2e"]
                Layout.preferredWidth: 96
                onClicked: dlg.close()
            }
            AccentButton {
                text: dlg.mode === "new" ? backend.tr("d.create") : backend.tr("set.save")
                Layout.preferredWidth: 110
                onClicked: {
                    var d = {
                        name: nameField.text,
                        old: dlg.editName,
                        loader: loaderBox.currentText,
                        mc: mcBox.currentText,
                        lver: lverBox.currentText,
                        ram: ramBox.value,
                        args: argsField.text,
                        fullscreen: fullscreenSw.checked
                    }
                    if (dlg.mode === "new") backend.createProfile(JSON.stringify(d))
                    else backend.editProfile(JSON.stringify(d))
                }
            }
        }
    }
}
