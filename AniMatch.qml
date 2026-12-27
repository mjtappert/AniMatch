pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import MediaFlo.PluginControls 1.0

// AniMatch's window: whether AniDB is MediaFlo's preferred source, how titles and seasons are matched, and the AniDB
// client the requests name. Searching and fetching run in animematch.py when MediaFlo matches files.
// It is drawn with MediaFlo's shared plugin controls (MediaFlo 1.14.5 and later), so it looks like part of MediaFlo.
Rectangle {
    id: root
    implicitWidth: 760
    implicitHeight: 680
    color: windowColor
    // MediaFlo's messages float above the footer bar.
    property int messageInset: footerBar.visible ? footerBar.height : 0

    readonly property var host: typeof transcoder === "undefined" ? null : transcoder // qmllint disable unqualified
    readonly property var hostTheme: typeof theme === "undefined" ? null : theme // qmllint disable unqualified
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
    readonly property color borderColor: hostTheme ? hostTheme.border : systemColors.mid
    readonly property color accentColor: hostTheme ? hostTheme.accent : systemColors.highlight
    readonly property color badColor: hostTheme && hostTheme.red ? hostTheme.red : "#d64541"
    readonly property color animeColor: "#e9407a"
    readonly property real cornerScale: hostTheme ? hostTheme.corner : 1
    // The AniDB logo drawn for this theme: dark ink on light windows, light ink on dark ones.
    readonly property bool darkTheme: (windowColor.r * 0.299 + windowColor.g * 0.587 + windowColor.b * 0.114) < 0.5

    // The same window sizes as MediaFlo's other plugin windows.
    readonly property string windowSize: job.windowSize ?? (job.fullScreen ? "fullScreen" : "standard")
    readonly property var windowSizes: [
        { label: qsTr("Small"), value: "small" },
        { label: qsTr("Standard"), value: "standard" },
        { label: qsTr("Large"), value: "large" },
        { label: qsTr("Maximize"), value: "maximized" },
        { label: qsTr("Full screen"), value: "fullScreen", shortcut: "F11" }
    ]

    readonly property var titleLanguages: [
        { text: qsTr("English"), value: "english" },
        { text: qsTr("Romaji"), value: "romaji" },
        { text: qsTr("Japanese"), value: "japanese" }
    ]

    property bool dirty: false
    // AniDB's state from the adapter: {pausedFor, animeCount, cacheBytes}.
    property var anidb: ({})

    function refreshAniDB() {
        const answer = host ? host.queryMetadata("status", {}) : ""
        try {
            anidb = answer ? JSON.parse(answer) : {}
        } catch (error) {
            anidb = {}
        }
    }

    // Clears the cache and shows how it went; returns {ok, text} so a remote request can pass the same words on.
    function clearCache() {
        const answer = host.queryMetadata("clearCache", {})
        let freed = 0
        try {
            freed = answer ? JSON.parse(answer).freed : 0
        } catch (error) {
            freed = 0
        }
        const result = answer ? { ok: true, text: qsTr("Cleared %1 of cached anime. Each is fetched again when next needed.").arg(sizeText(freed)) }
                              : { ok: false, text: qsTr("Could not clear the cache.") }
        host.showMessage(result.text, result.ok ? "good" : "bad")
        refreshAniDB()
        return result
    }

    // Sizes in MediaFlo's units (decimal GB or binary GiB) from MediaFlo 1.19.4; before that, as AniMatch showed them.
    readonly property string sizeUnits: theme.sizeUnits ?? ""
    function sizeText(bytes) {
        if (sizeUnits !== "" && typeof theme.sizeText === "function")
            return theme.sizeText(bytes)
        if (bytes >= 1024 * 1024)
            return qsTr("%1 MB").arg((bytes / (1024 * 1024)).toFixed(1))
        return qsTr("%1 KB").arg(Math.max(bytes > 0 ? 1 : 0, Math.round(bytes / 1024)))
    }

    Timer {
        // A ban pause counts down, and matching in MediaFlo fills the cache, so the card stays current while open.
        interval: 60000
        repeat: true
        running: !!root.host
        onTriggered: root.refreshAniDB()
    }

    SystemPalette { id: systemColors }

    function setWindowSize(name) {
        host.setWindowSize(name)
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
            host.showMessage(qsTr("AniDB client names use only lowercase letters and digits."), "bad")
            return false
        }
        if (version !== "" && !/^[0-9]+$/.test(version)) {
            host.showMessage(qsTr("The client version is a whole number, such as 1."), "bad")
            return false
        }
        // The registered defaults are stored as empty, so a later AniMatch can change them.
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
            host.showMessage(qsTr("Saved. AniMatch uses these settings from the next search."), "good")
        } else {
            host.showMessage(qsTr("Could not save the settings."), "bad")
        }
        return ok !== false
    }

    // Only one source can be preferred: turning one on hands the preference over from any other, turning it off
    // hands it back to TMDB.
    function setPreferred(source, checked) {
        if (!supported)
            return
        if (host.preferSource(checked ? source.key : "") === false)
            host.showMessage(qsTr("%1 could not be made the preferred source.").arg(source.name), "bad")
    }

    Component.onCompleted: {
        load()
        refreshAniDB()
        shareRemote()
    }

    // Remote control (MediaFlo 1.17.0 and later): MediaFlo on the user's other computer shows AniMatch's sources and
    // the settings a user would change from afar, applied and saved at once, and can clear the cache. The AniDB client
    // name and version stay on this computer.
    readonly property bool remoteControl: !!host && job.remoteControl === true && typeof host.setRemote === "function"
    readonly property bool savedMapSeasons: saved.mapSeasons !== false && saved.mapSeasons !== "false"
    readonly property string cacheText: !anidb.animeCount ? qsTr("No anime cached yet.")
                                        : qsTr("%n anime, %1", "", anidb.animeCount).arg(sizeText(anidb.cacheBytes || 0))
    readonly property var remoteDescription: ({
        summary: !supported ? qsTr("Update MediaFlo to use AniMatch")
                 : preferredName !== "" ? qsTr("%1 is MediaFlo's preferred source").arg(preferredName)
                 : qsTr("%1 is searched alongside MediaFlo's other sources").arg(sourceNames),
        items: sources.map(source => {
            const paused = source.key === "anidb" ? (anidb.pausedFor || 0) : 0
            return {
                id: source.key,
                title: source.name,
                detail: source.key === "anidb" ? cacheText : "",
                status: paused > 0 ? qsTr("Paused for %1 h after a ban").arg(Math.ceil(paused / 3600))
                        : preferredKey === source.key ? qsTr("Preferred source") : qsTr("Searched alongside"),
                level: paused > 0 ? "warning" : preferredKey === source.key ? "good" : "info"
            }
        }),
        settings: sources.map(source => ({
            key: "preferred." + source.key, type: "switch", enabled: supported,
            label: qsTr("Use %1 as MediaFlo's preferred source").arg(source.name),
            value: preferredKey === source.key
        })).concat([
            { key: "titleLanguage", type: "choice", label: qsTr("Title language"), enabled: supported,
              value: saved.titleLanguage || "english",
              options: titleLanguages.map(entry => ({ value: entry.value, label: entry.text })),
              note: qsTr("Show and episode titles in this language when AniDB has them, otherwise in romaji.") },
            { key: "mapSeasons", type: "switch", label: qsTr("Map TV seasons to AniDB entries"), enabled: supported,
              value: savedMapSeasons }
        ]),
        actions: [
            { key: "clearCache", label: qsTr("Clear cache"), enabled: supported && (anidb.animeCount || 0) > 0,
              note: qsTr("Forget the cached anime. AniDB's title list, the season mapping and any ban pause are kept."),
              confirm: qsTr("Forget the cached anime? Each is fetched from AniDB again when next needed.") }
        ]
    })
    function shareRemote() {
        if (host && remoteControl)
            host.setRemote(remoteDescription)
    }
    onRemoteDescriptionChanged: shareRemote()
    onRemoteControlChanged: shareRemote()

    property int handledRemote: 0
    // Handled from the host's signal rather than a binding on job: answering changes the host's state, which would
    // otherwise happen while job itself is being updated.
    Connections {
        target: root.host
        ignoreUnknownSignals: true
        function onChanged() { root.handleRemote() }
    }

    // Saves one setting changed from the other computer, keeping the others as saved, and shows it in the window
    // without touching anything edited here but not yet saved.
    function saveRemoteSetting(key, value) {
        const options = {
            titleLanguage: saved.titleLanguage || "english",
            mapSeasons: savedMapSeasons,
            client: saved.client || "",
            clientVersion: saved.clientVersion ? String(saved.clientVersion) : ""
        }
        options[key] = value
        if (host.savePluginSettings(options) === false)
            return false
        if (key === "titleLanguage")
            languageChoice.currentIndex = Math.max(0, titleLanguages.findIndex(entry => entry.value === value))
        else
            mapSwitch.checked = value
        return true
    }

    function handleRemote() {
        const request = host && host.state.remoteRequest ? host.state.remoteRequest : { serial: 0 }
        if (!remoteControl || request.serial <= handledRemote)
            return
        handledRemote = request.serial
        let ok = true
        let message = ""
        if (request.kind === "setting" && request.key.startsWith("preferred.")) {
            const key = request.key.slice("preferred.".length)
            const source = sources.find(found => found.key === key)
            ok = !!source && host.preferSource(request.value ? key : "") !== false
            if (!ok)
                message = qsTr("%1 could not be made the preferred source.").arg(source ? source.name : key)
        } else if (request.kind === "setting" && (request.key === "titleLanguage" || request.key === "mapSeasons")) {
            ok = saveRemoteSetting(request.key, request.value)
            if (!ok)
                message = qsTr("Could not save the settings.")
        } else if (request.kind === "action" && request.key === "clearCache") {
            const result = clearCache()
            ok = result.ok
            message = result.text
        } else {
            ok = false
            message = qsTr("AniMatch cannot do that.")
        }
        host.remoteDone(request.serial, ok, message)
    }
    // Coming back to the window after matching in MediaFlo shows the cache as it is now.
    readonly property bool windowActive: Window.active
    onWindowActiveChanged: if (windowActive) refreshAniDB()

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

    // A provider's credit in the About popup: its badge, the attribution it asks for, and how AniMatch follows its rules.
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

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Header: AniMatch's logo and name, the About button that credits AniDB, and the window size.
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
                Accessible.name: qsTr("AniMatch logo")
            }
            ColumnLayout {
                spacing: 1
                Text {
                    text: qsTr("AniMatch")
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

            AboutButton {
                objectName: "animeMatchAbout"
                license: qsTr("Free software under the MIT License, provided as is.")
                // One credit per provider AniMatch uses. A new provider adds its own ProviderCredit here.
                ProviderCredit {
                    objectName: "anidbCredit"
                    name: "AniDB"
                    badge: root.darkTheme ? "anidb-dark.svg" : "anidb.svg"
                    attribution: qsTr("Anime information from AniDB (<a href=\"https://anidb.net\">anidb.net</a>), used under AniDB's API terms. AniMatch is not affiliated with or endorsed by AniDB.")
                    note: qsTr("AniMatch caches what AniDB sends and asks it at most once every two and a half seconds, following AniDB's rules for its API.")
                }
                LinkText {
                    text: qsTr("Season mapping from the community <a href=\"https://github.com/Anime-Lists/anime-lists\">Anime-Lists</a> project.")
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
                tip: qsTr("Window size")
                Accessible.name: qsTr("Window size")
                Accessible.role: Accessible.ButtonMenu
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
                            text: !root.supported ? qsTr("Update MediaFlo to use AniMatch")
                                  : root.preferredName !== "" ? qsTr("%1 is MediaFlo's preferred source").arg(root.preferredName)
                                  : qsTr("%1 is searched alongside MediaFlo's other sources").arg(root.sourceNames)
                            color: root.textColor
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            Layout.fillWidth: true
                            text: !root.supported ? qsTr("AniMatch needs MediaFlo 1.14.5 or later.")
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
                    description: qsTr("How AniMatch searches AniDB and names what it finds.")
                    enabled: root.supported
                    opacity: enabled ? 1 : 0.6
                    // One switch per source the plugin offers, so a new provider gets its own automatically.
                    Repeater {
                        model: root.sources
                        FormSwitch {
                            required property var modelData
                            objectName: "preferredSwitch-" + modelData.key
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
                            onActivated: root.dirty = true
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
                        onToggled: root.dirty = true
                    }
                    Hint {
                        text: qsTr("AniDB lists each season as its own anime. With this on, Season 2 episodes come from the AniDB entry for the second season, found with the Anime-Lists mapping. Season 0 is AniDB's specials.")
                    }
                }

                // Settings of each provider AniMatch uses, one card each. A new provider adds its own card here.
                Card {
                    objectName: "anidbCard"
                    title: qsTr("AniDB")
                    description: qsTr("Advanced: the AniDB client AniMatch names in its requests. AniMatch's registered client, animematch version 1, works for everyone.")
                    enabled: root.supported
                    opacity: enabled ? 1 : 0.6
                    StatusPill {
                        objectName: "anidbStatus"
                        readonly property real pausedFor: root.anidb.pausedFor || 0
                        visible: root.anidb.pausedFor !== undefined
                        label: pausedFor > 0 ? qsTr("AniDB paused for %1 h after a ban").arg(Math.ceil(pausedFor / 3600))
                                             : qsTr("AniDB ready")
                        level: pausedFor > 0 ? "warning" : "good"
                    }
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
                                onTextEdited: root.dirty = true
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
                                onTextEdited: root.dirty = true
                            }
                        }
                    }
                    Hint {
                        text: qsTr("Only change these to use an HTTP client you registered at anidb.net yourself.")
                    }
                }

                Card {
                    objectName: "cacheCard"
                    title: qsTr("Cache")
                    description: qsTr("What AniMatch keeps on this computer so it asks AniDB as little as possible.")
                    enabled: root.supported
                    opacity: enabled ? 1 : 0.6
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        Text {
                            objectName: "cacheSummary"
                            Layout.fillWidth: true
                            text: !root.anidb.animeCount ? qsTr("No anime cached yet.")
                                  : qsTr("%n anime, %1", "", root.anidb.animeCount).arg(root.sizeText(root.anidb.cacheBytes || 0))
                            color: root.textColor
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                        ActionButton {
                            objectName: "clearCacheButton"
                            text: qsTr("Clear cache")
                            iconName: "trash"
                            enabled: (root.anidb.animeCount || 0) > 0
                            tip: qsTr("Forget the cached anime. AniDB's title list, the season mapping and any ban pause are kept.")
                            onClicked: root.clearCache()
                        }
                    }
                }

                Card {
                    title: qsTr("How AniMatch uses AniDB")
                    Text {
                        Layout.fillWidth: true
                        text: qsTr("AniDB asks apps to go easy on its servers, so AniMatch waits at least two and a half seconds between requests and keeps what it fetches on this computer. Each anime is fetched at most once a day, or once a week after it has finished airing. Searches use AniDB's title list, downloaded at most once a day, so new titles can take a day to appear. If AniDB ever bans this computer, AniMatch stops asking for 24 hours.")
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
            id: footerBar
            Layout.fillWidth: true
            implicitHeight: 58
            color: root.windowColor
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: root.borderColor }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22
                anchors.rightMargin: 22
                spacing: 8
                Hint {
                    objectName: "animeMatchStatus"
                    text: root.dirty ? qsTr("Save to keep your changes.") : ""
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
