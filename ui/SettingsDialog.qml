import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

// Ustawienia launchera (motyw, domyślne źródło modpacków, klucz CurseForge)
// Zapis w config/settings.json i config/cf_key.txt, tym samym co w launcher.py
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
    // szerokość dopasowuje się do najdłuższego tekstu (inne języki), nie większa niż okno programu
    width: Math.min(Math.max(460, contentCol.implicitWidth + leftPadding + rightPadding),
                    Overlay.overlay ? Overlay.overlay.width - 40 : 900)
    closePolicy: Popup.CloseOnEscape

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
    property string startTheme: "orange"
    property string errorText: ""
    property bool restartNeeded: false
    property var langCodes: []
    property string accentValue: ""
    property string baseTheme: "orange"
    property string profilesValue: ""
    property string profilesDefault: ""
    readonly property var modeCodes: ["dark", "light"]
    function hex(c) {
        return "#" + [c.r, c.g, c.b].map(v => Math.round(v * 255).toString(16).padStart(2, "0")).join("")
    }
    ColorDialog {
        id: colorDlg
        title: backend.tr("set.accent")
        selectedColor: dlg.accentValue || backend.accent[0]
        onAccepted: {
            dlg.accentValue = dlg.hex(selectedColor)
            themeBox.currentIndex = themeBox.model.length - 1  // "custom"
        }
    }
    FileDialog {
        id: bgDlg
        title: backend.tr("set.bgPick")
        nameFilters: ["Obrazy (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: backend.setBackground(decodeURIComponent(selectedFile.toString().replace("file:///", "")))
    }

    FolderDialog {
        id: profDlg
        title: backend.tr("set.profilesPick")
        onAccepted: dlg.profilesValue = decodeURIComponent(selectedFolder.toString().replace("file:///", ""))
    }

    function openSettings() {
        var s = backend.settingsData()
        startTheme = s.theme
        baseTheme = s.theme
        themeBox.model = s.themes.concat(["custom"])
        langCodes = s.languages.map(l => l.code)
        langBox.model = s.languages.map(l => l.name)
        langBox.currentIndex = Math.max(0, langCodes.indexOf(s.language))
        themeBox.currentIndex = s.accent ? s.themes.length : Math.max(0, s.themes.indexOf(s.theme))
        sourceBox.currentIndex = s.source === "modrinth" ? 1 : 0
        keyField.text = s.key
        nickField.text = s.nick
        storeField.text = s.storeUrl
        offlineSw.checked = s.offline
        modeBox.currentIndex = s.mode === "light" ? 1 : 0
        accentValue = s.accent || ""
        profilesValue = s.profilesDir || ""
        profilesDefault = s.profilesDefault || ""
        errorText = ""
        restartNeeded = false
        open()
    }

    Connections {
        target: backend
        function onSettingsDone(text) {
            var r = JSON.parse(text)
            if (!r.ok) {
                dlg.errorText = r.error
                return
            }
            if (r.restart) {
                dlg.restartNeeded = true   // motyw działa po ponownym uruchomieniu
            } else {
                dlg.close()
            }
        }
    }

    component Field: ComboBox {
        id: combo
        implicitHeight: 36
        font.pixelSize: 13
        contentItem: Text {
            leftPadding: 12
            rightPadding: 30
            text: combo.displayText
            color: backend.pal["#eeeeee"]
            font: combo.font
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 6
            color: backend.pal["#242424"]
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
            color: backend.pal["#242424"]
            border.color: parent.activeFocus ? dlg.accent : backend.pal["#333333"]
            border.width: 1
        }
    }

    ColumnLayout {
        id: contentCol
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
                text: backend.tr("set.title")
                color: "#ffffff"
                font.pixelSize: 17
                font.bold: true
                Layout.fillWidth: true
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 14
            rowSpacing: 10

            Label { text: backend.tr("set.language"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Field {
                id: langBox
                Layout.fillWidth: true
            }

            Label { text: backend.tr("set.theme"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Field {
                id: themeBox
                Layout.fillWidth: true
            }

            Label { text: backend.tr("set.uiMode"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Field {
                id: modeBox
                Layout.fillWidth: true
                model: [backend.tr("mode.dark"), backend.tr("mode.light")]
            }

            Label { text: backend.tr("set.accent"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Rectangle {
                    Layout.preferredWidth: 28
                    Layout.preferredHeight: 28
                    radius: 4
                    color: dlg.accentValue || backend.accent[0]
                    border.color: backend.pal["#555555"]
                    border.width: 1
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: colorDlg.open()
                    }
                }
                AccentButton { text: backend.tr("set.accentPick"); fill: backend.pal["#2e2e2e"]; onClicked: colorDlg.open() }
                AccentButton { text: backend.tr("set.accentReset"); fill: backend.pal["#2e2e2e"]; onClicked: { dlg.accentValue = ""; themeBox.currentIndex = Math.max(0, themeBox.model.indexOf(dlg.baseTheme)) } }
                Item { Layout.fillWidth: true }
            }

            Label { text: backend.tr("set.bg"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                AccentButton { text: backend.tr("set.bgPick"); onClicked: bgDlg.open() }
                AccentButton {
                    visible: backend.bgMode === "image"
                    text: backend.tr("set.bgClear")
                    fill: backend.pal["#2e2e2e"]
                    onClicked: backend.clearBackground()
                }
                Item { Layout.fillWidth: true }
            }

            Label { text: backend.tr("set.source"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13; wrapMode: Text.Wrap }
            Field {
                id: sourceBox
                Layout.fillWidth: true
                model: ["CurseForge", "Modrinth"]
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Label { text: backend.tr("set.key"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13; wrapMode: Text.Wrap }
                Item { Layout.fillWidth: true }
                Rectangle {
                    id: keyHelp
                    Layout.preferredWidth: 18
                    Layout.preferredHeight: 18
                    radius: 9
                    color: helpArea.containsMouse ? Qt.lighter(backend.pal["#2e2e2e"], 1.4) : backend.pal["#2e2e2e"]
                    border.color: backend.pal["#555555"]
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: "?"
                        color: backend.pal["#dddddd"]
                        font.pixelSize: 12
                        font.bold: true
                    }
                    MouseArea {
                        id: helpArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: backend.openCfGuide()
                    }
                    ToolTip.visible: helpArea.containsMouse
                    ToolTip.delay: 400
                    ToolTip.text: backend.tr("set.keyHelp")
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Input {
                    id: keyField
                    Layout.fillWidth: true
                    echoMode: showKey.checked ? TextInput.Normal : TextInput.Password
                    placeholderText: backend.tr("set.keyPh")
                }
                Rectangle {
                    id: showKey
                    property bool checked: false
                    Layout.preferredWidth: 34
                    Layout.preferredHeight: 34
                    radius: 6
                    color: showArea.containsMouse ? Qt.lighter(backend.pal["#2e2e2e"], 1.3) : backend.pal["#2e2e2e"]
                    border.color: backend.pal["#555555"]
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: showKey.checked ? "\u25C9" : "\u25CE"
                        color: showKey.checked ? dlg.accent : backend.pal["#dddddd"]
                        font.pixelSize: 16
                    }
                    MouseArea {
                        id: showArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: showKey.checked = !showKey.checked
                    }
                }
            }

            Label { text: backend.tr("set.nick"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Input {
                id: nickField
                Layout.fillWidth: true
                placeholderText: backend.tr("set.nickPh")
            }

            Label { text: backend.tr("set.profiles"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Input {
                    Layout.fillWidth: true
                    readOnly: true
                    text: dlg.profilesValue || dlg.profilesDefault
                }
                AccentButton { text: backend.tr("set.profilesPick"); onClicked: profDlg.open() }
                AccentButton {
                    visible: dlg.profilesValue !== ""
                    text: backend.tr("set.profilesDefault")
                    fill: backend.pal["#2e2e2e"]
                    onClicked: dlg.profilesValue = ""
                }
            }
            Label {
                Layout.columnSpan: 2
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: backend.pal["#888888"]
                text: backend.tr("set.profilesNote")
            }

            Label { text: backend.tr("set.store"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            Input {
                id: storeField
                Layout.fillWidth: true
                placeholderText: "https://twojadomena.pl/kali"
            }

            Label { text: backend.tr("set.mode"); color: backend.pal["#aaaaaa"]; font.pixelSize: 13 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Switch {
                    id: offlineSw
                    // ten sam przełącznik co przy modach
                    indicator: Rectangle {
                        implicitWidth: 44
                        implicitHeight: 24
                        radius: 12
                        x: offlineSw.leftPadding
                        y: offlineSw.height / 2 - height / 2
                        color: offlineSw.checked ? dlg.accent : backend.pal["#4a4a4a"]
                        Behavior on color { ColorAnimation { duration: 150 } }
                        Rectangle {
                            width: 18
                            height: 18
                            radius: 9
                            y: 3
                            x: offlineSw.checked ? parent.width - width - 3 : 3
                            color: "#ffffff"
                            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                        }
                    }
                }
                Label {
                    text: offlineSw.checked ? backend.tr("set.offline") : backend.tr("set.online")
                    color: backend.pal["#eeeeee"]
                    font.pixelSize: 13
                }
            }
        }

        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 12
            color: backend.pal["#888888"]
            text: backend.tr("set.langNote")
        }
        Label {
            Layout.fillWidth: true
            visible: dlg.restartNeeded
            wrapMode: Text.Wrap
            font.pixelSize: 12
            color: "#ffb74d"
            text: backend.tr("set.restartNote")
        }
        Label {
            Layout.fillWidth: true
            visible: dlg.errorText !== ""
            wrapMode: Text.Wrap
            font.pixelSize: 12
            color: "#ff8a80"
            text: dlg.errorText
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            spacing: 10

            Item { Layout.fillWidth: true }
            AccentButton {
                text: dlg.restartNeeded ? backend.tr("set.close") : backend.tr("set.cancel")
                fill: backend.pal["#2e2e2e"]
                Layout.preferredWidth: 96
                onClicked: dlg.close()
            }
            AccentButton {
                visible: dlg.restartNeeded
                text: backend.tr("set.restartBtn")
                Layout.preferredWidth: 150
                onClicked: backend.restartApp()
            }
            AccentButton {
                visible: !dlg.restartNeeded
                text: backend.tr("set.save")
                Layout.preferredWidth: 110
                onClicked: backend.saveSettings(JSON.stringify({
                    language: dlg.langCodes[langBox.currentIndex],
                    theme: themeBox.currentText === "custom" ? dlg.baseTheme : themeBox.currentText,
                    source: sourceBox.currentIndex === 1 ? "modrinth" : "curseforge",
                    key: keyField.text,
                    nick: nickField.text.trim(),
                    storeUrl: storeField.text.trim(),
                    offline: offlineSw.checked,
                    mode: dlg.modeCodes[modeBox.currentIndex],
                    accent: themeBox.currentText === "custom" ? dlg.accentValue : "",
                    profilesDir: dlg.profilesValue
                }))
            }
        }
    }
}
