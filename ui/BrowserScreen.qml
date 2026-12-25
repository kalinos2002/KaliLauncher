import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    spacing: 10
    readonly property color accent: backend.accent[0]
    property string source: backend.source
    property string sort: "Pobrania"
    property var loaders: []
    property int openTab: 0
    property string kind: "mod"       // mod, modpack, resourcepack, shader, datapack
    readonly property var kindKeys: backend.browseMode ? ["modpack", "mod", "resourcepack", "shader", "datapack"]
        : (backend.profileMode ? ["mod", "resourcepack", "shader", "datapack"] : ["modpack"])
    readonly property var kindLabels: backend.browseMode
        ? [backend.tr("browser.kind.modpacks"), backend.tr("browser.kind.mods"), backend.tr("browser.kind.resourcepacks"), backend.tr("browser.kind.shaders"), backend.tr("browser.kind.datapacks")]
        : (backend.profileMode ? [backend.tr("browser.kind.mods"), backend.tr("browser.kind.resourcepacks"), backend.tr("browser.kind.shaders"), backend.tr("browser.kind.datapacks")] : [backend.tr("browser.kind.modpacks")])
    property var versions: []           // wybrane wersje Minecrafta (filtr)
    property string mcFilter: ""       // tekst wpisany w polu wersji
    property string query: ""
    readonly property var sorts: ["Pobrania", "Ostatnio aktualizowane", "Najnowsze", "Popularność"]
    readonly property var sortLabels: [backend.tr("browser.sort.downloads"), backend.tr("browser.sort.updated"), backend.tr("browser.sort.newest"), backend.tr("browser.sort.popularity")]

    // 20 pozycji na stronę; kolejne dociągane automatycznie (bez przycisku)
    function run(reset) {
        backend.search(query, source, JSON.stringify(loaders), sort, reset ? 0 : backend.results.length,
                       JSON.stringify(versions), kind)
    }
    // pozycja przewijania zapamiętana przed dociągnięciem kolejnej strony
    property real keepY: -1
    // blokada: backend.search() emituje resultsChanged synchronicznie, bez tego powstaje nieskończona pętla
    property bool busy: false
    function maybeMore() {
        if (busy) return
        if (backend.canMore && !backend.loading
                && (list.contentHeight <= list.height || list.contentY + list.height > list.contentHeight - 400)) {
            busy = true
            keepY = list.contentY
            run(false)
            busy = false
        }
    }
    function restoreY() {
        if (keepY > 0) {
            var y = Math.min(keepY, Math.max(0, list.contentHeight - list.height))
            wheelAnim.stop()
            list.contentY = y
        }
        keepY = -1
    }
    Component.onCompleted: { kind = backend.profileMode ? "mod" : "modpack"; run(true) }

    // zaokrąglone kontrolki w ciemnym stylu, bez zielonych przycisków
    component RoundCombo: ComboBox {
        id: rc
        implicitHeight: 36
        font.pixelSize: 13
        contentItem: Text {
            leftPadding: 12
            rightPadding: 30
            text: rc.displayText
            color: backend.pal.text
            font: rc.font
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 6
            color: backend.pal.card
            border.color: rc.activeFocus || rc.popup.visible ? root.accent : backend.pal["#333333"]
            border.width: 1
        }
        indicator: Text {
            x: rc.width - width - 12
            y: (rc.height - height) / 2
            text: "⌄"
            color: backend.pal["#888888"]
            font.pixelSize: 16
        }
        popup: Popup {
            y: rc.height + 2
            width: rc.width
            implicitHeight: Math.min(contentItem.implicitHeight, 260)
            padding: 4
            background: Rectangle { color: backend.pal.card; radius: 6; border.color: backend.pal["#333333"] }
            contentItem: ListView {
                clip: true
                implicitHeight: contentHeight
                model: rc.popup.visible ? rc.delegateModel : null
                currentIndex: rc.highlightedIndex
            }
        }
        delegate: ItemDelegate {
            width: rc.width - 8
            height: 30
            contentItem: Text {
                text: modelData
                color: highlighted ? root.accent : backend.pal.text
                font.pixelSize: 13
                verticalAlignment: Text.AlignVCenter
                leftPadding: 8
            }
            background: Rectangle { color: highlighted ? backend.pal["#333333"] : "transparent"; radius: 4 }
            highlighted: rc.highlightedIndex === index
        }
    }

    Connections {
        target: backend
        function onResultsChanged() {
            if (root.busy) return   // echo synchroniczne z search(), prawdziwe wyniki przyjdą później
            // model zostaje odświeżony i ListView resetuje contentY, więc przywracamy po przeliczeniu layoutu
            Qt.callLater(root.restoreY)
            root.maybeMore()
        }
        // popup projektu otwiera się i zamyka razem ze stanem w Pythonie
        function onProjectChanged() {
            if (backend.projectOpen) {
                tabs.currentIndex = root.openTab
                root.openTab = 0
                proj.open()
            } else {
                proj.close()
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        AccentButton { text: backend.tr("browser.back"); onClicked: backend.back() }
        Label {
            text: backend.browseTitle
            color: backend.pal.text
            font.pixelSize: 18
            font.bold: true
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        AccentButton {
            text: "Modrinth"
            fill: root.source === "modrinth" ? root.accent : backend.pal["#3a3a3a"]
            onClicked: { root.source = "modrinth"; root.run(true) }
        }
        AccentButton {
            text: "CurseForge"
            fill: root.source === "curseforge" ? root.accent : backend.pal["#3a3a3a"]
            onClicked: { root.source = "curseforge"; root.run(true) }
        }
        // KALI pojawia się tylko wtedy, gdy adres sklepu w ustawieniach faktycznie odpowiada
        AccentButton {
            visible: backend.storeOk
            text: "KALI"
            fill: root.source === "kali" ? root.accent : backend.pal["#3a3a3a"]
            onClicked: { root.source = "kali"; root.run(true) }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        TextField {
            Layout.fillWidth: true
            implicitHeight: 36
            placeholderText: backend.tr("browser.search")
            color: backend.pal.text
            placeholderTextColor: backend.pal["#777777"]
            font.pixelSize: 13
            leftPadding: 12
            background: Rectangle {
                radius: 6
                color: backend.pal.card
                border.color: parent.activeFocus ? root.accent : backend.pal["#333333"]
                border.width: 1
            }
            onAccepted: { root.query = text; root.run(true) }
        }
        RoundCombo {
            Layout.preferredWidth: 190
            model: root.sortLabels
            onActivated: { root.sort = root.sorts[currentIndex]; root.run(true) }
        }
    }

    // wiersz filtrów: typ paczki i loader; wersja gry pod sortowaniem
    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        Row {
            Layout.alignment: Qt.AlignVCenter
            spacing: 0
            Repeater {
                model: root.kindKeys.length
                delegate: Item {
                    required property int index
                    width: kindLbl.implicitWidth + 26
                    height: 36
                    Text {
                        id: kindLbl
                        anchors.centerIn: parent
                        text: root.kindLabels[index]
                        color: root.kind === root.kindKeys[index] ? root.accent : backend.pal["#999999"]
                        font.pixelSize: 13
                        font.bold: root.kind === root.kindKeys[index]
                    }
                    Rectangle {
                        visible: index < root.kindKeys.length - 1
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: 1
                        height: 16
                        color: backend.pal["#333333"]
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: { root.kind = root.kindKeys[index]; root.run(true) }
                    }
                }
            }
        }
        AccentButton {
            id: brLoaderBtn
            implicitHeight: 36
            Layout.preferredWidth: 130
            enabled: root.kind === "mod" || root.kind === "modpack"
            fill: root.loaders.length ? root.accent : backend.pal["#2e2e2e"]
            text: backend.tr("browser.loader") + (root.loaders.length ? " (" + root.loaders.length + ")" : "") + "  ▾"
            onClicked: brLoaderPick.opened ? brLoaderPick.close() : brLoaderPick.open()
            Popup {
                id: brLoaderPick
                parent: brLoaderBtn
                y: brLoaderBtn.height + 4
                width: 170
                height: Math.min(200, brLoaderList.contentHeight + 12)
                padding: 6
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                background: Rectangle { color: backend.pal.card; radius: 6; border.color: root.accent; border.width: 1 }
                contentItem: ListView {
                    id: brLoaderList
                    clip: true
                    spacing: 2
                    model: ["fabric", "quilt", "forge", "neoforge", "legacyfabric"]
                    delegate: SmallCheck {
                        required property string modelData
                        width: brLoaderList.width
                        text: modelData === "legacyfabric" ? "Legacy Fabric" : modelData
                        checked: root.loaders.indexOf(modelData) >= 0
                        onToggled: { root.loaders = root.togglePick(root.loaders, modelData); root.run(true) }
                    }
                }
            }
        }
        AccentButton {
            id: brVerBtn
            implicitHeight: 36
            Layout.preferredWidth: 150
            fill: root.versions.length ? root.accent : backend.pal["#2e2e2e"]
            text: backend.tr("browser.gameVersion") + (root.versions.length ? " (" + root.versions.length + ")" : "") + "  ▾"
            onClicked: brVerPick.opened ? brVerPick.close() : brVerPick.open()
            Popup {
                id: brVerPick
                parent: brVerBtn
                y: brVerBtn.height + 4
                width: 190
                height: Math.min(260, brVerList.contentHeight + 12)
                padding: 6
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                background: Rectangle { color: backend.pal.card; radius: 6; border.color: root.accent; border.width: 1 }
                contentItem: ListView {
                    id: brVerList
                    clip: true
                    spacing: 2
                    model: backend.mcVersions
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    delegate: SmallCheck {
                        required property string modelData
                        width: brVerList.width
                        text: modelData
                        checked: root.versions.indexOf(modelData) >= 0
                        onToggled: root.toggleVersion(modelData)
                    }
                }
            }
        }
        Item { Layout.fillWidth: true }
    }

    // filtr wersji Minecrafta: pole z plakietkami; lista rozwija się jako okno nad wynikami
    function toggleVersion(v) {
        var arr = root.versions.slice()
        var i = arr.indexOf(v)
        if (i >= 0) arr.splice(i, 1)
        else arr.push(v)
        root.versions = arr
        root.run(true)
    }
    // okno wyboru profilu dla dodawanych modów i paczek zasobów
    TargetDialog { }

    property var projMc: []   // wybrane wersje gry w zakładce Wersje (pusto = wszystkie)
    property var projLd: []   // wybrane loadery w zakładce Wersje (pusto = wszystkie)
    readonly property var mcFilterOpts: distinctFlat((backend.project.versions || []).map(v => v.gv || []))
    readonly property var ldFilterOpts: distinctFlat((backend.project.versions || []).map(v => (v.loaders || "").split(", ").filter(x => x !== "")))
    function togglePick(list, value) {
        var arr = list.slice()
        var i = arr.indexOf(value)
        if (i >= 0) arr.splice(i, 1)
        else arr.push(value)
        return arr
    }
    function distinctFlat(lists) {
        var out = []
        lists.forEach(l => l.forEach(x => { if (out.indexOf(x) < 0) out.push(x) }))
        return out
    }
    function mcFiltered() {
        return backend.mcVersions.filter(v => root.mcFilter === "" || v.indexOf(root.mcFilter) >= 0)
    }
    function toggleMc() {
        if (mcPop.opened) mcPop.close()
        else mcPop.open()
    }

    ListView {
        id: list
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 4
        model: backend.results
        reuseItems: true
        cacheBuffer: 800
        boundsBehavior: Flickable.StopAtBounds
        interactive: false
        onContentYChanged: if (root.keepY < 0 && !root.busy) root.maybeMore()
        onHeightChanged: root.maybeMore()

        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: (event) => {
                var delta = event.angleDelta.y !== 0 ? event.angleDelta.y : event.pixelDelta.y
                wheelAnim.to = Math.max(0, Math.min(list.contentHeight - list.height,
                                        (wheelAnim.running ? wheelAnim.to : list.contentY) - delta * 1.2))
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
            height: 96
            radius: 6
            color: modelData.installed ? backend.pal.cardDim : backend.pal.card

            // kliknięcie w wiersz otwiera projekt; przyciski leżą wyżej i działają osobno
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: (root.source === "kali" ? backend.installKali(modelData.pid) : backend.openProject(modelData.pid, root.source))
                onEntered: parent.color = backend.pal.hover
                onExited: parent.color = backend.pal.card
            }

            RowLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 12

                Rectangle {
                    opacity: modelData.installed ? 0.45 : 1
                    Layout.preferredWidth: 56
                    Layout.preferredHeight: 56
                    radius: 6
                    color: backend.pal["#333"]
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: modelData.icon
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        visible: modelData.icon !== ""
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: modelData.icon === ""
                        text: modelData.title.charAt(0).toUpperCase()
                        color: "#ffd9c7"
                        font.pixelSize: 22
                        font.bold: true
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    opacity: modelData.installed ? 0.45 : 1
                    Label {
                        text: modelData.title + "   |   " + modelData.author
                        color: backend.pal.text
                        font.bold: true
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Label {
                        text: modelData.desc
                        color: backend.pal["#aaaaaa"]
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Row {
                        spacing: 6
                        Chip { label: "↓ " + modelData.downloads }
                        Chip { label: "🕒 " + (modelData.stats ? modelData.stats.date : "") }
                        Chip {
                            label: modelData.stats
                                   ? "🎮 " + modelData.stats.game + (modelData.stats.more > 0 ? "  +" + modelData.stats.more : "")
                                   : ""
                        }
                        Chip { label: modelData.stats && modelData.stats.loaders ? "⚙ " + modelData.stats.loaders : "" }
                    }
                }

                AccentButton {
                    visible: !modelData.installed
                    text: backend.tr("browser.install")
                    Layout.preferredWidth: 110
                    onClicked: backend.install(modelData.pid, modelData.title, root.kind)
                }
                AccentButton {
                    visible: modelData.installed
                    text: backend.tr("browser.changeVersion")
                    fill: backend.pal["#3a3a3a"]
                    Layout.preferredWidth: 130
                    onClicked: {
                        root.openTab = 1          // od razu zakładka Wersje
                        (root.source === "kali" ? backend.installKali(modelData.pid) : backend.openProject(modelData.pid, root.source))
                    }
                }
            }
        }

        footer: Item {
            width: list.width
            height: 44
            Label {
                anchors.centerIn: parent
                visible: backend.loading
                text: backend.tr("home.loading")
                color: backend.pal["#aaaaaa"]
            }
        }
    }

    // ---- popup projektu: nagłówek ze statystykami, zakładki Opis i Wersje ----
    Popup {
        id: proj
        parent: Overlay.overlay
        property real slide: 0    // przesunięcie przy zamykaniu: okno zjeżdża w dół
        x: Overlay.overlay ? (Overlay.overlay.width - width) / 2 : 0
        y: Overlay.overlay ? (Overlay.overlay.height - height) / 2 + slide : 0
        width: Overlay.overlay ? Math.min(1000, Overlay.overlay.width - 80) : 900
        height: Overlay.overlay ? Overlay.overlay.height - 60 : 600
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
        padding: 16
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: Rectangle {
            color: backend.pal.header
            radius: 8
            border.color: root.accent
            border.width: 1
        }
        onClosed: backend.closeProject()

        ColumnLayout {
            anchors.fill: parent
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Rectangle {
                    Layout.preferredWidth: 64
                    Layout.preferredHeight: 64
                    radius: 6
                    color: backend.pal["#333"]
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: backend.project.icon || ""
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        visible: (backend.project.icon || "") !== ""
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Label {
                        text: backend.project.title || ""
                        color: backend.pal.text
                        font.pixelSize: 20
                        font.bold: true
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Label {
                        text: backend.project.desc || ""
                        color: backend.pal["#aaaaaa"]
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                        Layout.fillWidth: true
                    }
                    Row {
                        spacing: 6
                        Chip { label: "↓ " + (backend.project.downloads || "") }
                        Chip { label: backend.project.stats ? "🕒 " + backend.project.stats.date : "" }
                        Chip {
                            label: backend.project.stats
                                   ? "🎮 " + backend.project.stats.game + (backend.project.stats.more > 0 ? "  +" + backend.project.stats.more : "")
                                   : ""
                        }
                        Chip { label: backend.project.stats && backend.project.stats.loaders ? "⚙ " + backend.project.stats.loaders : "" }
                        Chip { label: backend.tr("browser.source").replace("{name}", backend.project.source === "modrinth" ? "Modrinth" : "CurseForge") }
                    }
                }

                AccentButton {
                    text: backend.project.installed ? backend.tr("browser.installed") : backend.tr("browser.install")
                    enabled: !backend.project.installed
                    Layout.preferredWidth: 130
                    onClicked: backend.install(backend.project.pid, backend.project.title, root.kind)
                }
                AccentButton {
                    text: "✕"
                    fill: backend.pal["#3a3a3a"]
                    Layout.preferredWidth: 44
                    onClicked: proj.close()
                }
            }

            RowLayout {
                spacing: 8
                AccentButton {
                    text: backend.tr("browser.description")
                    fill: tabs.currentIndex === 0 ? root.accent : backend.pal["#3a3a3a"]
                    onClicked: tabs.currentIndex = 0
                }
                AccentButton {
                    text: backend.tr("browser.versions")
                    fill: tabs.currentIndex === 1 ? root.accent : backend.pal["#3a3a3a"]
                    onClicked: tabs.currentIndex = 1
                }
            }

            Label {
                Layout.fillWidth: true
                visible: (backend.project.error || "") !== ""
                text: backend.project.error || ""
                color: "#ff8a80"
                wrapMode: Text.Wrap
            }

            StackLayout {
                id: tabs
                Layout.fillWidth: true
                Layout.fillHeight: true

                // Opis: Markdown renderowany przez Qt (nagłówki, listy, pogrubienia, linki)
                Flickable {
                    id: bodyFlick
                    clip: true
                    contentWidth: width
                    contentHeight: bodyText.height
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                    Text {
                        id: bodyText
                        width: bodyFlick.width - 16
                        text: backend.project.body || ""
                        textFormat: Text.MarkdownText
                        wrapMode: Text.Wrap
                        color: backend.pal["#dddddd"]
                        linkColor: root.accent
                        font.pixelSize: 14
                        lineHeight: 1.2
                        onLinkActivated: (link) => Qt.openUrlExternally(link)
                    }
                    Label {
                        anchors.centerIn: parent
                        visible: backend.projectLoading
                        text: backend.tr("home.loading")
                        color: backend.pal["#aaaaaa"]
                    }
                }

                // Wersje: tabela z nazwą, numerem, datą, wersją gry, loaderem i typem
                ColumnLayout {
                    spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 10
                        Layout.rightMargin: 10
                        spacing: 10
                        Label { text: backend.tr("browser.name"); color: backend.pal["#888"]; font.pixelSize: 12; Layout.fillWidth: true }
                        Label { text: backend.tr("browser.number"); color: backend.pal["#888"]; font.pixelSize: 12; Layout.preferredWidth: 110 }
                        Label { text: backend.tr("browser.date"); color: backend.pal["#888"]; font.pixelSize: 12; Layout.preferredWidth: 90 }
                        Label { text: backend.tr("browser.game"); color: backend.pal["#888"]; font.pixelSize: 12; Layout.preferredWidth: 150 }
                        Label { text: backend.tr("browser.loader"); color: backend.pal["#888"]; font.pixelSize: 12; Layout.preferredWidth: 110 }
                        Label { text: backend.tr("browser.type"); color: backend.pal["#888"]; font.pixelSize: 12; Layout.preferredWidth: 70 }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 6
                        Layout.rightMargin: 6
                        spacing: 10
                        SmallCheck {
                            id: showAllBox
                            text: backend.tr("browser.showIncompatible")
                            palette.windowText: backend.pal["#aaaaaa"]
                            font.pixelSize: 12
                        }
                        Item { Layout.fillWidth: true }
                        AccentButton {
                            id: mcBtn
                            implicitHeight: 26
                            Layout.preferredWidth: 118
                            fill: backend.pal["#2e2e2e"]
                            text: backend.tr("browser.gameVersion") + (root.projMc.length ? " (" + root.projMc.length + ")" : "") + "  ▾"
                            onClicked: mcPick.opened ? mcPick.close() : mcPick.open()
                            Popup {
                                id: mcPick
                                parent: mcBtn
                                y: mcBtn.height + 4
                                width: 190
                                height: Math.min(240, mcPickList.contentHeight + 12)
                                padding: 6
                                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                                background: Rectangle { color: backend.pal.card; radius: 6; border.color: root.accent; border.width: 1 }
                                contentItem: ListView {
                                    id: mcPickList
                                    clip: true
                                    spacing: 2
                                    model: root.mcFilterOpts
                                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                                    delegate: SmallCheck {
                                        required property string modelData
                                        width: mcPickList.width
                                        text: modelData
                                        font.pixelSize: 12
                                        palette.windowText: backend.pal["#dddddd"]
                                        checked: root.projMc.indexOf(modelData) >= 0
                                        onToggled: root.projMc = root.togglePick(root.projMc, modelData)
                                    }
                                }
                            }
                        }
                        AccentButton {
                            id: ldBtn
                            implicitHeight: 26
                            Layout.preferredWidth: 110
                            fill: backend.pal["#2e2e2e"]
                            text: backend.tr("browser.loader") + (root.projLd.length ? " (" + root.projLd.length + ")" : "") + "  ▾"
                            onClicked: ldPick.opened ? ldPick.close() : ldPick.open()
                            Popup {
                                id: ldPick
                                parent: ldBtn
                                y: ldBtn.height + 4
                                width: 170
                                height: Math.min(240, ldPickList.contentHeight + 12)
                                padding: 6
                                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                                background: Rectangle { color: backend.pal.card; radius: 6; border.color: root.accent; border.width: 1 }
                                contentItem: ListView {
                                    id: ldPickList
                                    clip: true
                                    spacing: 2
                                    model: root.ldFilterOpts
                                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                                    delegate: SmallCheck {
                                        required property string modelData
                                        width: ldPickList.width
                                        text: modelData
                                        font.pixelSize: 12
                                        palette.windowText: backend.pal["#dddddd"]
                                        checked: root.projLd.indexOf(modelData) >= 0
                                        onToggled: root.projLd = root.togglePick(root.projLd, modelData)
                                    }
                                }
                            }
                        }
                    }
                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 2
                        model: (backend.project.versions || []).filter(v =>
                            (showAllBox.checked || v.ok)
                            && (root.projMc.length === 0 || (v.gv || []).some(g => root.projMc.indexOf(g) >= 0))
                            && (root.projLd.length === 0 || (v.loaders || "").split(", ").some(l => root.projLd.indexOf(l) >= 0)))
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        delegate: Rectangle {
                            required property var modelData
                            width: ListView.view.width - 12
                            height: 30
                            radius: 4
                            color: backend.pal.card
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                spacing: 10
                                Label { text: modelData.name; color: backend.pal.text; elide: Text.ElideRight; Layout.fillWidth: true }
                                Label { text: modelData.number; color: backend.pal["#ccc"]; Layout.preferredWidth: 110; elide: Text.ElideRight }
                                Label { text: modelData.date; color: backend.pal["#aaa"]; Layout.preferredWidth: 90 }
                                Label { text: modelData.game; color: backend.pal["#aaa"]; Layout.preferredWidth: 150; elide: Text.ElideRight }
                                Label { text: modelData.loaders; color: backend.pal["#aaa"]; Layout.preferredWidth: 110; elide: Text.ElideRight }
                                Label {
                                    text: modelData.type
                                    color: modelData.type === "release" ? "#7ddc8a" : "#ffd21f"
                                    Layout.preferredWidth: 70
                                }
                                AccentButton {
                                    id: verBtn
                                    property bool armed: false   // modpack: najpierw „Na pewno?”
                                    Layout.preferredWidth: 120
                                    implicitHeight: 26
                                    enabled: !modelData.installed
                                    fill: modelData.installed ? backend.pal["#2e2e2e"] : (armed ? "#b3261e" : root.accent)
                                    text: modelData.installed ? backend.tr("browser.installedVersion") : (armed ? backend.tr("p.sure") : backend.tr("browser.install"))
                                    onClicked: {
                                        if (backend.project.hasPack && !armed) {
                                            armed = true
                                            armTimer.restart()
                                        } else {
                                            armed = false
                                            backend.installVersion(modelData.id)
                                        }
                                    }
                                    Timer {
                                        id: armTimer
                                        interval: 4000
                                        onTriggered: verBtn.armed = false
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
