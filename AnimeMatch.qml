pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import MediaFlo.PluginControls 1.0

// AnimeMatch's window: whether AniDB is MediaFlo's preferred source, how titles and seasons are matched, and the AniDB
// client the requests name. Searching and fetching run in animematch.py when MediaFlo matches files.
// The components below mirror MediaFlo's own Settings controls, so the window looks like part of MediaFlo.
Rectangle {
    id: root
    implicitWidth: 760
    implicitHeight: 680
    color: windowColor

    readonly property var host: typeof transcoder === "undefined" ? null : transcoder // qmllint disable unqualified
    readonly property var hostTheme: typeof theme === "undefined" ? null : theme // qmllint disable unqualified
    readonly property var hostIcons: typeof icons === "undefined" ? ({}) : icons // qmllint disable unqualified
    readonly property var job: host ? host.state : ({})
    readonly property var saved: job.pluginSettings || ({})
    readonly property bool supported: job.canSupplyMetadata === true
    readonly property bool preferred: job.preferredSource === true
    // The plugin's metadata sources, one per provider ({id, key, name}), and the key of the one that is preferred.
    readonly property var sources: Array.isArray(job.metadataSources) && job.metadataSources.length > 0
                                   ? job.metadataSources : [{ "key": "anidb", "name": "AniDB" }]
    readonly property string preferredKey: typeof job.preferredSourceKey === "string" ? job.preferredSourceKey
                                           : preferred ? sources[0].key : ""
    readonly property string preferredName: {
        for (let i = 0; i < sources.length; i++)
            if (sources[i].key === preferredKey)
                return sources[i].name
        return ""
    }
    readonly property string sourceNames: sources.map(found => found.name).join(", ")
    readonly property bool wide: width >= 620

    readonly property color windowColor: hostTheme ? hostTheme.window : systemColors.window
    readonly property color textColor: hostTheme ? hostTheme.text : systemColors.windowText
    readonly property color mutedColor: hostTheme ? hostTheme.muted : systemColors.placeholderText
    readonly property color panelColor: hostTheme ? hostTheme.panel : systemColors.base
    readonly property color raisedColor: hostTheme ? hostTheme.raised : systemColors.button
    readonly property color selectedColor: hostTheme ? hostTheme.selected : systemColors.midlight
    readonly property color borderColor: hostTheme ? hostTheme.border : systemColors.mid
    readonly property color accentColor: hostTheme ? hostTheme.accent : systemColors.highlight
    readonly property color accentTextColor: hostTheme ? hostTheme.accentText : systemColors.highlightedText
    readonly property color goodColor: hostTheme && hostTheme.ready ? hostTheme.ready : "#2ea043"
    readonly property color badColor: hostTheme && hostTheme.red ? hostTheme.red : "#d64541"
    readonly property color warnColor: hostTheme && hostTheme.orange ? hostTheme.orange : "#e27d1e"
    readonly property color animeColor: "#e9407a"
    readonly property real cornerScale: hostTheme ? hostTheme.corner : 1
    // The AniDB logo drawn for this theme: dark ink on light windows, light ink on dark ones.
    readonly property bool darkTheme: (windowColor.r * 0.299 + windowColor.g * 0.587 + windowColor.b * 0.114) < 0.5

    // The same window sizes as TME's size button; MediaFlo before setWindowSize only maximizes or goes full screen.
    readonly property bool canSizeWindow: typeof host?.setWindowSize === "function"
    readonly property string windowSize: job.windowSize ?? (job.fullScreen ? "fullScreen" : "standard")
    readonly property var windowSizes: (canSizeWindow ? [
        { label: qsTr("Small"), value: "small" },
        { label: qsTr("Standard"), value: "standard" },
        { label: qsTr("Large"), value: "large" }
    ] : [{ label: qsTr("Standard"), value: "standard" }]).concat([
        { label: qsTr("Maximize"), value: "maximized" },
        { label: qsTr("Full screen"), value: "fullScreen", shortcut: "F11" }
    ])

    readonly property var titleLanguages: [
        { text: qsTr("English"), value: "english" },
        { text: qsTr("Romaji"), value: "romaji" },
        { text: qsTr("Japanese"), value: "japanese" }
    ]

    property bool dirty: false
    property string notice: ""
    property bool noticeOk: true

    SystemPalette { id: systemColors }

    function setWindowSize(name) {
        if (canSizeWindow)
            host.setWindowSize(name)
        else if (name === "fullScreen")
            host.showFullScreen()
        else if (name === "maximized")
            host.showMaximized()
        else
            host.showNormal()
    }

    readonly property string defaultClient: "animematch"
    readonly property string defaultClientVersion: "1"

    function load() {
        const language = saved.titleLanguage || "english"
        languageChoice.currentIndex = Math.max(0, titleLanguages.findIndex(entry => entry.value === language))
        mapSwitch.checked = saved.mapSeasons !== false && saved.mapSeasons !== "false"
        clientField.text = saved.client || defaultClient
        versionField.text = saved.clientVersion ? String(saved.clientVersion) : defaultClientVersion
        dirty = false
    }

    function save() {
        if (!host)
            return false
        let client = clientField.text.trim().toLowerCase()
        let version = versionField.text.trim()
        if (client !== "" && !/^[a-z0-9]+$/.test(client)) {
            notice = qsTr("AniDB client names use only lowercase letters and digits.")
            noticeOk = false
            return false
        }
        if (version !== "" && !/^[0-9]+$/.test(version)) {
            notice = qsTr("The client version is a whole number, such as 1.")
            noticeOk = false
            return false
        }
        // The registered defaults are stored as empty, so a later AnimeMatch can change them.
        if (client === defaultClient || client === "")
            client = ""
        if (version === defaultClientVersion || version === "")
            version = ""
        const ok = host.savePluginSettings({
            titleLanguage: languageChoice.currentValue || "english",
            mapSeasons: mapSwitch.checked,
            client: client,
            clientVersion: version
        })
        if (ok !== false) {
            dirty = false
            notice = qsTr("Saved. AnimeMatch uses these settings from the next search.")
            noticeOk = true
        } else {
            notice = qsTr("Could not save the settings.")
            noticeOk = false
        }
        return ok !== false
    }

    // Only one source can be preferred: turning one on hands the preference over from any other, turning it off
    // hands it back to TMDB.
    function setPreferred(source, checked) {
        if (!supported)
            return
        if (host.preferSource(checked ? source.key : "") === false) {
            notice = qsTr("%1 could not be made the preferred source.").arg(source.name)
            noticeOk = false
        }
    }

    onDirtyChanged: if (dirty) notice = ""
    Component.onCompleted: load()

    // MediaFlo's line icons, drawn in `ink`.
    component Glyph: Image {
        property string iconName: ""
        property color ink: root.textColor
        readonly property string drawing: root.hostIcons[iconName] || ""
        visible: drawing !== ""
        width: 16
        height: 16
        sourceSize: Qt.size(width, height)
        source: visible ? "data:image/svg+xml;utf8," + encodeURIComponent(drawing.replace("COLOR", String(ink))) : ""
    }

    // A small rounded label with a coloured dot, as MediaFlo marks states.
    component StatePill: Rectangle {
        property string label: ""
        property color tone: root.mutedColor
        implicitWidth: pillText.implicitWidth + 28
        implicitHeight: 20
        radius: root.cornerScale > 0 ? height / 2 : 2
        color: Qt.rgba(tone.r, tone.g, tone.b, 0.16)
        border.width: 1
        border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.4)
        Accessible.ignored: true
        Rectangle {
            x: 9
            anchors.verticalCenter: parent.verticalCenter
            width: 6
            height: 6
            radius: 3
            color: parent.tone
        }
        Text {
            id: pillText
            x: 19
            anchors.verticalCenter: parent.verticalCenter
            text: parent.label
            textFormat: Text.PlainText
            color: root.textColor
            font.pixelSize: 11
            font.weight: Font.DemiBold
        }
    }

    component Hint: Text {
        Layout.fillWidth: true
        color: root.mutedColor
        font.pixelSize: 11
        wrapMode: Text.WordWrap
    }

    // A Settings card: panel, rounded, with a title and a short description.
    component Card: Rectangle {
        id: card
        property string title: ""
        property string description: ""
        default property alias content: body.data
        Layout.fillWidth: true
        implicitHeight: cardContent.implicitHeight + 30
        radius: 14 * root.cornerScale
        color: root.panelColor
        border.color: root.borderColor
        ColumnLayout {
            id: cardContent
            anchors { fill: parent; margins: 15 }
            spacing: 11
            Text {
                Layout.fillWidth: true
                text: card.title
                color: root.textColor
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            Text {
                Layout.fillWidth: true
                visible: card.description !== ""
                text: card.description
                color: root.mutedColor
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            ColumnLayout {
                id: body
                Layout.fillWidth: true
                spacing: 12
            }
        }
    }

    // A muted label over its control, as in Settings.
    component Labeled: ColumnLayout {
        property string label: ""
        Layout.fillWidth: true
        spacing: 5
        Text {
            text: parent.label
            color: root.mutedColor
            font.pixelSize: 12
        }
    }

    component FormTextField: TextField {
        id: field
        Layout.fillWidth: true
        implicitHeight: 36
        leftPadding: 10
        rightPadding: 10
        font.pixelSize: 13
        verticalAlignment: TextInput.AlignVCenter
        color: root.textColor
        placeholderTextColor: root.mutedColor
        selectionColor: root.accentColor
        selectedTextColor: root.accentTextColor
        opacity: enabled ? 1 : 0.48
        selectByMouse: true
        onTextEdited: root.dirty = true
        Accessible.role: Accessible.EditableText
        background: Rectangle {
            radius: 8 * root.cornerScale
            color: root.windowColor
            border.width: field.activeFocus ? 1 : 0
            border.color: root.accentColor
        }
    }

    component ActionButton: Button {
        id: button
        property bool primary: false
        property bool danger: false
        property string iconName: ""
        property string tip: ""
        readonly property color ink: primary ? root.accentTextColor : danger ? root.badColor : root.textColor
        padding: 8
        leftPadding: 14
        rightPadding: 14
        implicitHeight: 34
        opacity: enabled ? 1 : 0.48
        Accessible.name: text
        ToolTip.visible: hovered && tip !== ""
        ToolTip.text: tip
        ToolTip.delay: 500
        contentItem: Item {
            implicitWidth: caption.implicitWidth + (glyph.visible ? 22 : 0)
            implicitHeight: caption.implicitHeight
            Row {
                anchors.centerIn: parent
                spacing: 6
                Glyph {
                    id: glyph
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: button.iconName
                    ink: button.ink
                }
                Text {
                    id: caption
                    anchors.verticalCenter: parent.verticalCenter
                    text: button.text
                    color: button.ink
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
            }
        }
        background: Rectangle {
            radius: 8 * root.cornerScale
            color: button.primary ? (button.down ? Qt.darker(root.accentColor, 1.15) : button.hovered ? Qt.lighter(root.accentColor, 1.1) : root.accentColor)
                   : button.down || button.hovered ? root.raisedColor : "transparent"
            border.width: button.primary && !button.activeFocus ? 0 : 1
            border.color: button.activeFocus ? (button.primary ? root.textColor : root.accentColor) : root.borderColor
        }
    }

    component FormSelect: ComboBox {
        id: select
        Layout.preferredWidth: 300
        Layout.maximumWidth: 360
        textRole: "text"
        valueRole: "value"
        font.pixelSize: 12
        implicitHeight: 36
        leftPadding: 10
        rightPadding: 28
        opacity: enabled ? 1 : 0.48
        property bool setting: true
        onActivated: if (setting) root.dirty = true
        contentItem: Text {
            text: select.displayText
            color: root.textColor
            font.pixelSize: select.font.pixelSize
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        indicator: Text {
            x: select.width - width - 10
            y: (select.height - height) / 2
            text: select.popup.visible ? "\u2303" : "\u2304"
            color: root.mutedColor
            font.pixelSize: 12
        }
        background: Rectangle {
            color: root.windowColor
            radius: 8 * root.cornerScale
            border.width: select.visualFocus || select.popup.visible ? 1 : 0
            border.color: root.accentColor
        }
        delegate: ItemDelegate {
            id: option
            required property int index
            required property var modelData
            width: ListView.view ? ListView.view.width : select.width
            height: 32
            leftPadding: 8
            rightPadding: 8
            highlighted: select.highlightedIndex === index
            contentItem: Text {
                text: option.modelData.text
                color: root.textColor
                font.pixelSize: select.font.pixelSize
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
            background: Rectangle {
                radius: 6 * root.cornerScale
                color: select.currentIndex === option.index || option.highlighted ? root.selectedColor
                       : option.hovered ? root.panelColor : "transparent"
            }
        }
        popup: Popup {
            y: select.height + 2
            width: select.width
            implicitHeight: select.count * 32 + 8
            padding: 4
            background: Rectangle {
                radius: 8 * root.cornerScale
                color: root.raisedColor
                border.color: root.borderColor
            }
            contentItem: ListView {
                clip: true
                interactive: false
                model: select.popup.visible ? select.delegateModel : null
                currentIndex: select.highlightedIndex
            }
        }
    }

    // Text with links that open in the browser.
    component LinkText: Text {
        Layout.fillWidth: true
        textFormat: Text.StyledText
        linkColor: root.accentColor
        color: root.mutedColor
        font.pixelSize: 11
        wrapMode: Text.WordWrap
        onLinkActivated: link => Qt.openUrlExternally(link)
        HoverHandler { cursorShape: parent.hoveredLink !== "" ? Qt.PointingHandCursor : Qt.ArrowCursor }
    }

    // A provider's credit in the About popup: its badge, the attribution it asks for, and how AnimeMatch follows its rules.
    component ProviderCredit: ColumnLayout {
        property string name: ""
        property string badge: ""
        property string attribution: ""
        property string note: ""
        Layout.fillWidth: true
        spacing: 8
        Image {
            Layout.preferredWidth: 80
            Layout.preferredHeight: 25
            visible: parent.badge !== ""
            source: parent.badge !== "" ? Qt.resolvedUrl(parent.badge) : ""
            sourceSize: Qt.size(320, 72)
            fillMode: Image.PreserveAspectFit
            smooth: true
            Accessible.name: parent.name
        }
        LinkText {
            text: parent.attribution
            color: root.textColor
            font.pixelSize: 12
            lineHeight: 1.15
        }
        Text {
            Layout.fillWidth: true
            visible: text !== ""
            text: parent.note
            color: root.mutedColor
            font.pixelSize: 11
            wrapMode: Text.WordWrap
        }
    }

    component FormSwitch: Switch {
        id: toggle
        implicitHeight: 26
        padding: 0
        spacing: 9
        opacity: enabled ? 1 : 0.48
        // Off for switches that change the view rather than a setting.
        property bool setting: true
        onToggled: if (setting) root.dirty = true
        indicator: Rectangle {
            width: 38
            height: 22
            y: (toggle.height - height) / 2
            radius: root.cornerScale > 0 ? 11 : 2
            color: toggle.checked ? root.accentColor : root.borderColor
            border.width: toggle.visualFocus ? 1 : 0
            border.color: root.textColor
            Behavior on color { ColorAnimation { duration: 140 } }
            Rectangle {
                width: 18
                height: 18
                x: toggle.checked ? parent.width - width - 2 : 2
                y: 2
                radius: root.cornerScale > 0 ? 9 : 2
                color: "white"
                Behavior on x { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            }
        }
        contentItem: Text {
            leftPadding: toggle.indicator.width + toggle.spacing
            text: toggle.text
            color: root.textColor
            font.pixelSize: 12
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.WordWrap
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Header: AnimeMatch's logo and name, the About button that credits AniDB, and the window size.
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 22
            Layout.rightMargin: 22
            Layout.topMargin: 18
            Layout.bottomMargin: 14
            spacing: 12
            Image {
                objectName: "animeMatchLogo"
                Layout.preferredWidth: 40
                Layout.preferredHeight: 40
                source: Qt.resolvedUrl("logo.svg")
                sourceSize: Qt.size(80, 80)
                smooth: true
                Accessible.name: qsTr("AnimeMatch logo")
            }
            ColumnLayout {
                spacing: 1
                Text {
                    text: qsTr("AnimeMatch")
                    color: root.textColor
                    font.pixelSize: 21
                    font.weight: Font.Bold
                }
                Text {
                    objectName: "animeMatchTagline"
                    text: qsTr("Find the right episode for every anime.")
                    color: root.mutedColor
                    font.pixelSize: 12
                }
            }
            Item { Layout.fillWidth: true }

            ActionButton {
                id: aboutButton
                objectName: "animeMatchAbout"
                implicitWidth: 30
                implicitHeight: 30
                padding: 0
                leftPadding: 0
                rightPadding: 0
                iconName: "info"
                Accessible.name: qsTr("About AnimeMatch")
                ToolTip.text: Accessible.name
                ToolTip.visible: hovered && !aboutPopup.visible
                ToolTip.delay: 500
                onClicked: aboutPopup.visible ? aboutPopup.close() : aboutPopup.open()

                Popup {
                    id: aboutPopup
                    objectName: "animeMatchAboutPopup"
                    y: aboutButton.height + 4
                    x: aboutButton.width - width
                    width: 360
                    padding: 14
                    focus: true
                    background: Rectangle {
                        radius: 10 * root.cornerScale
                        color: root.panelColor
                        border.color: root.borderColor
                    }
                    contentItem: ColumnLayout {
                        spacing: 8
                        Text {
                            text: root.job.pluginVersion ? qsTr("About AnimeMatch %1").arg(root.job.pluginVersion) : qsTr("About AnimeMatch")
                            color: root.textColor
                            font.pixelSize: 14
                            font.weight: Font.Bold
                        }
                        // One credit per provider AnimeMatch uses. A new provider adds its own ProviderCredit here.
                        ProviderCredit {
                            objectName: "anidbCredit"
                            name: "AniDB"
                            badge: root.darkTheme ? "anidb-dark.svg" : "anidb.svg"
                            attribution: qsTr("Anime information from AniDB (<a href=\"https://anidb.net\">anidb.net</a>), used under AniDB's API terms. AnimeMatch is not affiliated with or endorsed by AniDB.")
                            note: qsTr("AnimeMatch caches what AniDB sends and asks it at most once every two and a half seconds, following AniDB's rules for its API.")
                        }
                        LinkText {
                            text: qsTr("Season mapping from the community <a href=\"https://github.com/Anime-Lists/anime-lists\">Anime-Lists</a> project.")
                        }
                        LinkText {
                            text: qsTr("Free software under the MIT License, provided as is.") + " <a href=\"https://github.com/mjtappert/AnimeMatch\">github.com/mjtappert/AnimeMatch</a>"
                        }
                    }
                }
            }

            ActionButton {
                id: sizeButton
                objectName: "windowSizeButton"
                implicitWidth: 30
                implicitHeight: 30
                padding: 0
                leftPadding: 0
                rightPadding: 0
                iconName: root.job.fullScreen || root.job.maximized ? "collapse" : "expand"
                Accessible.name: qsTr("Window size")
                Accessible.role: Accessible.ButtonMenu
                ToolTip.text: Accessible.name
                ToolTip.visible: hovered && !windowMenu.visible
                ToolTip.delay: 500
                enabled: !!root.host
                onClicked: windowMenu.visible ? windowMenu.close() : windowMenu.open()

                Popup {
                    id: windowMenu
                    objectName: "windowSizeMenu"
                    y: sizeButton.height + 4
                    x: sizeButton.width - width
                    width: 200
                    padding: 6
                    focus: true
                    background: Rectangle {
                        radius: 10 * root.cornerScale
                        color: root.panelColor
                        border.color: root.borderColor
                    }
                    contentItem: Column {
                        spacing: 2
                        Repeater {
                            model: root.windowSizes
                            delegate: ItemDelegate {
                                id: sizeChoice
                                required property var modelData
                                objectName: "windowSize_" + modelData.value
                                readonly property bool current: root.windowSize === modelData.value
                                width: windowMenu.availableWidth
                                implicitHeight: 32
                                leftPadding: 8
                                rightPadding: 10
                                Accessible.role: Accessible.MenuItem
                                Accessible.name: modelData.label
                                Accessible.checkable: true
                                Accessible.checked: current
                                onClicked: {
                                    windowMenu.close()
                                    root.setWindowSize(modelData.value)
                                }
                                contentItem: RowLayout {
                                    spacing: 8
                                    Item {
                                        implicitWidth: 14
                                        implicitHeight: 14
                                        Glyph {
                                            anchors.fill: parent
                                            visible: sizeChoice.current && drawing !== ""
                                            iconName: "check"
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: sizeChoice.modelData.label
                                        color: root.textColor
                                        font.pixelSize: 13
                                        font.weight: sizeChoice.current ? Font.DemiBold : Font.Normal
                                    }
                                    Hint {
                                        Layout.fillWidth: false
                                        visible: text !== ""
                                        text: sizeChoice.modelData.shortcut ?? ""
                                    }
                                }
                                background: Rectangle {
                                    radius: 6 * root.cornerScale
                                    color: sizeChoice.hovered || sizeChoice.visualFocus ? root.raisedColor : "transparent"
                                }
                            }
                        }
                    }
                }
                contentItem: Item {
                    Glyph {
                        anchors.centerIn: parent
                        width: 14
                        height: 14
                        iconName: sizeButton.iconName
                        ink: sizeButton.ink
                        Accessible.ignored: true
                    }
                }
            }
        }

        Shortcut {
            sequence: "F11"
            enabled: !!root.host
            onActivated: root.host.toggleFullScreen()
        }

        Flickable {
            id: view
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            contentWidth: width
            contentHeight: cards.implicitHeight + 18
            ScrollBar.vertical: MediaScrollBar {}
            FastWheel { flickable: view }

            ColumnLayout {
                id: cards
                x: 18
                width: view.width - 36
                spacing: 14

                // The same banner MediaFlo's inspector uses: a tinted strip with a colored edge.
                Rectangle {
                    id: banner
                    objectName: "animeMatchBanner"
                    Layout.fillWidth: true
                    readonly property color tint: !root.supported ? root.badColor : root.preferred ? root.animeColor : root.mutedColor
                    implicitHeight: bannerBody.implicitHeight + 18
                    radius: 9 * root.cornerScale
                    color: Qt.rgba(tint.r, tint.g, tint.b, 0.14)
                    border.color: Qt.rgba(tint.r, tint.g, tint.b, 0.34)
                    Rectangle { width: 4; height: parent.height; radius: 2; color: banner.tint }
                    ColumnLayout {
                        id: bannerBody
                        x: 16
                        width: parent.width - 26
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 3
                        Text {
                            Layout.fillWidth: true
                            text: !root.supported ? qsTr("Update MediaFlo to use AnimeMatch")
                                  : root.preferredName !== "" ? qsTr("%1 is MediaFlo's preferred source").arg(root.preferredName)
                                  : qsTr("%1 is searched alongside MediaFlo's other sources").arg(root.sourceNames)
                            color: root.textColor
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            Layout.fillWidth: true
                            text: !root.supported ? qsTr("AnimeMatch needs MediaFlo 1.14.0 or later, which can use plugins as metadata sources.")
                                  : root.preferredName !== "" ? qsTr("Find matches and Match all search %1 first, and %1 wins ties with the other sources.").arg(root.preferredName)
                                  : qsTr("Find matches and Match all also search %1. Turn on a switch below to search it first.").arg(root.sourceNames)
                            color: root.mutedColor
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                    }
                }

                Card {
                    title: qsTr("Matching")
                    description: qsTr("How AnimeMatch searches AniDB and names what it finds.")
                    enabled: root.supported
                    opacity: enabled ? 1 : 0.6
                    // One switch per source the plugin offers, so a new provider gets its own automatically.
                    Repeater {
                        model: root.sources
                        FormSwitch {
                            required property var modelData
                            objectName: "preferredSwitch-" + modelData.key
                            setting: false
                            Layout.fillWidth: true
                            text: qsTr("Use %1 as MediaFlo's preferred source").arg(modelData.name)
                            checked: root.preferredKey === modelData.key
                            onToggled: {
                                root.setPreferred(modelData, checked)
                                checked = Qt.binding(() => root.preferredKey === modelData.key)
                            }
                        }
                    }
                    Hint {
                        text: qsTr("Takes effect at once. You can change it again in Settings → Matching & metadata.")
                    }
                    Labeled {
                        label: qsTr("Title language")
                        FormSelect {
                            id: languageChoice
                            objectName: "titleLanguage"
                            model: root.titleLanguages
                            Accessible.name: qsTr("Title language")
                        }
                    }
                    Hint {
                        text: qsTr("Show and episode titles in this language when AniDB has them, otherwise in romaji.")
                    }
                    FormSwitch {
                        id: mapSwitch
                        objectName: "mapSeasons"
                        Layout.fillWidth: true
                        text: qsTr("Map TV seasons to AniDB entries")
                        checked: true
                    }
                    Hint {
                        text: qsTr("AniDB lists each season as its own anime. With this on, Season 2 episodes come from the AniDB entry for the second season, found with the Anime-Lists mapping. Season 0 is AniDB's specials.")
                    }
                }

                // Settings of each provider AnimeMatch uses, one card each. A new provider adds its own card here.
                Card {
                    objectName: "anidbCard"
                    title: qsTr("AniDB")
                    description: qsTr("Advanced: the AniDB client AnimeMatch names in its requests. AnimeMatch's registered client, animematch version 1, works for everyone.")
                    enabled: root.supported
                    opacity: enabled ? 1 : 0.6
                    GridLayout {
                        Layout.fillWidth: true
                        columns: root.wide ? 2 : 1
                        columnSpacing: 12
                        rowSpacing: 12
                        Labeled {
                            label: qsTr("AniDB client name")
                            FormTextField {
                                id: clientField
                                objectName: "clientName"
                                placeholderText: root.defaultClient
                                maximumLength: 32
                                Accessible.name: qsTr("AniDB client name")
                            }
                        }
                        Labeled {
                            Layout.preferredWidth: root.wide ? 160 : -1
                            Layout.fillWidth: !root.wide
                            label: qsTr("Client version")
                            FormTextField {
                                id: versionField
                                objectName: "clientVersion"
                                placeholderText: root.defaultClientVersion
                                maximumLength: 6
                                inputMethodHints: Qt.ImhDigitsOnly
                                Accessible.name: qsTr("AniDB client version")
                            }
                        }
                    }
                    Hint {
                        text: qsTr("Only change these to use an HTTP client you registered at anidb.net yourself.")
                    }
                }

                Card {
                    title: qsTr("How AnimeMatch uses AniDB")
                    Text {
                        Layout.fillWidth: true
                        text: qsTr("AniDB asks apps to go easy on its servers, so AnimeMatch waits at least two and a half seconds between requests and keeps what it fetches on this computer. Each anime is fetched at most once a day, or once a week after it has finished airing. Searches use AniDB's title list, downloaded at most once a day, so new titles can take a day to appear. If AniDB ever bans this computer, AnimeMatch stops asking for 24 hours.")
                        color: root.textColor
                        font.pixelSize: 12
                        lineHeight: 1.2
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }

        // The footer bar of MediaFlo's Settings: status on the left, actions on the right.
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 58
            color: root.windowColor
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: root.borderColor }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22
                anchors.rightMargin: 22
                spacing: 8
                Rectangle {
                    visible: status.result
                    Layout.preferredWidth: 8
                    Layout.preferredHeight: 8
                    radius: 4
                    color: root.noticeOk ? root.goodColor : root.badColor
                }
                Text {
                    id: status
                    objectName: "animeMatchStatus"
                    readonly property bool result: root.notice !== ""
                    Layout.fillWidth: true
                    text: result ? root.notice : root.dirty ? qsTr("Save to keep your changes.") : ""
                    color: result ? (root.noticeOk ? root.goodColor : root.badColor) : root.mutedColor
                    font.pixelSize: result ? 12 : 11
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
                ActionButton {
                    objectName: "saveButton"
                    text: qsTr("Save")
                    primary: true
                    enabled: root.supported
                    onClicked: root.save()
                }
            }
        }
    }
}
