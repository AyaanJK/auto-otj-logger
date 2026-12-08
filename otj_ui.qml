import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: root
    objectName: "mainWindow"
    width: 1440
    height: 960
    minimumWidth: 1120
    minimumHeight: 760
    visible: true
    visibility: Window.Maximized
    title: "Auto OTJ Logger"
    color: micaEnabled
           ? "transparent"
           : (darkMode ? "#0B1020" : "#EEF3FA")

    property bool darkMode: backend.theme === "dark"
    property bool micaEnabled: backend.micaEnabled
    property string activePage: "logger"
    readonly property color ink: darkMode ? "#F4F7FC" : "#182337"
    readonly property color mutedInk: darkMode ? "#9DAAC0" : "#68768B"
    readonly property color card: darkMode ? "#D61A263B" : "#E8FFFFFF"
    readonly property color raisedCard: darkMode ? "#EF202D43" : "#F7FFFFFF"
    readonly property color outline: darkMode ? "#344158" : "#DCE4EF"
    readonly property color accent: "#4D8DFF"
    readonly property color field: darkMode ? "#172238" : "#F3F6FB"
    readonly property color green: darkMode ? "#83D7A5" : "#168455"
    readonly property color amber: darkMode ? "#FFD18A" : "#A96612"
    readonly property color red: darkMode ? "#FF9A9A" : "#BE3A45"

    onClosing: function(close) {
        if (backend.running) {
            close.accepted = false
            backend.warnCloseDuringRun()
        }
    }

    background: Rectangle {
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: root.darkMode
                       ? (root.micaEnabled ? "#C80B1020" : "#0B1020")
                       : (root.micaEnabled ? "#D9EAF1FC" : "#EAF1FC")
            }
            GradientStop {
                position: 0.55
                color: root.darkMode
                       ? (root.micaEnabled ? "#D0111B2D" : "#111B2D")
                       : (root.micaEnabled ? "#D9F1F5FB" : "#F1F5FB")
            }
            GradientStop {
                position: 1.0
                color: root.darkMode
                       ? (root.micaEnabled ? "#D0101827" : "#101827")
                       : (root.micaEnabled ? "#D9E8F0F9" : "#E8F0F9")
            }
        }
        Rectangle {
            width: 440
            height: 440
            radius: 220
            x: parent.width - width + 90
            y: -210
            color: root.darkMode ? "#124D8DFF" : "#254D8DFF"
        }
        Rectangle {
            width: 330
            height: 330
            radius: 165
            x: -180
            y: parent.height - 230
            color: root.darkMode ? "#1433B88A" : "#2433B88A"
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 16

        Rectangle {
            Layout.preferredWidth: 238
            Layout.fillHeight: true
            radius: 24
            color: root.darkMode ? "#CC111B2D" : "#DDFBFDFF"
            border.color: root.outline
            Behavior on color { ColorAnimation { duration: 220 } }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Rectangle {
                        width: 44
                        height: 44
                        radius: 15
                        gradient: Gradient {
                            GradientStop { position: 0; color: "#65A2FF" }
                            GradientStop { position: 1; color: "#526DEB" }
                        }
                        Text {
                            anchors.centerIn: parent
                            text: "OTJ"
                            color: "white"
                            font.pixelSize: 13
                            font.weight: Font.Bold
                        }
                    }
                    ColumnLayout {
                        spacing: 1
                        Text {
                            text: "Auto OTJ"
                            color: root.ink
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: "LEARNING LOGGER"
                            color: root.mutedInk
                            font.pixelSize: 9
                            font.letterSpacing: 1.5
                        }
                    }
                }

                Item { Layout.preferredHeight: 40 }

                Text {
                    text: "WORKSPACE"
                    color: root.mutedInk
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.4
                    leftPadding: 8
                }
                Item { Layout.preferredHeight: 10 }

                Repeater {
                    model: [
                        { label: "Logger", icon: "✦", page: "logger" },
                        { label: "History", icon: "◷", page: "history" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 48
                        radius: 15
                        color: root.activePage === modelData.page
                               ? (root.darkMode ? "#304D8DFF" : "#244D8DFF")
                               : "transparent"
                        scale: navMouse.containsMouse ? 1.015 : 1.0
                        Behavior on color { ColorAnimation { duration: 180 } }
                        Behavior on scale {
                            NumberAnimation { duration: 150; easing.type: Easing.OutCubic }
                        }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 12
                            spacing: 12
                            Text {
                                text: modelData.icon
                                color: root.activePage === modelData.page
                                       ? root.accent : root.mutedInk
                                font.pixelSize: 18
                                Layout.preferredWidth: 22
                                horizontalAlignment: Text.AlignHCenter
                            }
                            Text {
                                text: modelData.label
                                color: root.activePage === modelData.page
                                       ? root.ink : root.mutedInk
                                font.pixelSize: 13
                                font.weight: root.activePage === modelData.page
                                             ? Font.DemiBold : Font.Normal
                                Layout.fillWidth: true
                            }
                            Rectangle {
                                visible: root.activePage === modelData.page
                                width: 5
                                height: 5
                                radius: 3
                                color: root.accent
                            }
                        }
                        MouseArea {
                            id: navMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.navigate(modelData.page)
                        }
                    }
                }

                Item { Layout.fillHeight: true }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: root.outline
                }
                Item { Layout.preferredHeight: 16 }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Rectangle {
                        width: 34
                        height: 34
                        radius: 12
                        color: root.field
                        Text {
                            anchors.centerIn: parent
                            text: root.darkMode ? "☾" : "☀"
                            color: root.accent
                            font.pixelSize: 16
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text {
                            text: root.darkMode ? "Dark appearance" : "Light appearance"
                            color: root.ink
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: "Switch theme"
                            color: root.mutedInk
                            font.pixelSize: 10
                        }
                    }
                    Switch {
                        checked: root.darkMode
                        onToggled: backend.toggleTheme()
                        indicator: Rectangle {
                            implicitWidth: 38
                            implicitHeight: 22
                            x: parent.leftPadding
                            y: parent.height / 2 - height / 2
                            radius: 11
                            color: parent.checked ? root.accent : root.outline
                            Behavior on color { ColorAnimation { duration: 180 } }
                            Rectangle {
                                x: parent.checked ? parent.width - width - 3 : 3
                                y: 3
                                width: 16
                                height: 16
                                radius: 8
                                color: "white"
                                Behavior on x {
                                    NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                                }
                            }
                        }
                        Button {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 34
                            text: "About and licenses"
                            onClicked: licensePopup.open()
                            contentItem: Text {
                                text: "About and licenses"
                                color: root.mutedInk
                                font.pixelSize: 10
                                horizontalAlignment: Text.AlignLeft
                                verticalAlignment: Text.AlignVCenter
                            }
                            background: Rectangle {
                                radius: 10
                                color: "transparent"
                            }
                        }
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                Text {
                    text: root.activePage === "logger"
                          ? "OTJ workspace  /  Logger"
                          : "OTJ workspace  /  Submission history"
                    color: root.mutedInk
                    font.pixelSize: 12
                    Layout.fillWidth: true
                }
                Rectangle {
                    radius: 12
                    color: root.card
                    border.color: root.outline
                    Layout.preferredWidth: 112
                    Layout.preferredHeight: 34
                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 7
                        Rectangle {
                            width: 7
                            height: 7
                            radius: 4
                            color: backend.running ? root.amber : root.green
                        }
                        Text {
                            text: backend.running ? "Working" : "Ready"
                            color: root.ink
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                    }
                }
            }

            StackView {
                id: pageStack
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                initialItem: loggerPage
                replaceEnter: Transition {
                    ParallelAnimation {
                        NumberAnimation {
                            property: "x"
                            from: 36
                            to: 0
                            duration: 260
                            easing.type: Easing.OutCubic
                        }
                        NumberAnimation {
                            property: "opacity"
                            from: 0
                            to: 1
                            duration: 220
                        }
                    }
                }
                replaceExit: Transition {
                    ParallelAnimation {
                        NumberAnimation {
                            property: "x"
                            to: -18
                            duration: 180
                            easing.type: Easing.InCubic
                        }
                        NumberAnimation {
                            property: "opacity"
                            to: 0
                            duration: 160
                        }
                    }
                }
            }
        }
    }

    function navigate(page) {
        if (page === activePage)
            return
        activePage = page
        pageStack.replace(page === "history" ? historyPage : loggerPage)
    }

    Component {
        id: loggerPage
        Item {
            ColumnLayout {
                anchors.fill: parent
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 64
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "Your learning, well logged."
                            color: root.ink
                            font.pixelSize: 26
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: "Prepare, review and safely record your off-the-job evidence."
                            color: root.mutedInk
                            font.pixelSize: 12
                        }
                    }
                    Rectangle {
                        radius: 14
                        color: root.card
                        border.color: root.outline
                        Layout.preferredWidth: 138
                        Layout.preferredHeight: 38
                        RowLayout {
                            anchors.centerIn: parent
                            spacing: 7
                            Text { text: "✦"; color: root.accent; font.pixelSize: 14 }
                            Text {
                                text: "Private workspace"
                                color: root.mutedInk
                                font.pixelSize: 10
                            }
                        }
                    }
                }

                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded
                    ColumnLayout {
                        width: parent.width
                        spacing: 14

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12
                            Repeater {
                                model: [
                                    { label: "Pending", value: backend.pendingEntries, color: root.accent, icon: "◷" },
                                    { label: "Logged", value: backend.confirmedEntries, color: root.green, icon: "✓" },
                                    { label: "Needs review", value: backend.reviewEntries, color: root.amber, icon: "!" },
                                    { label: "Total entries", value: backend.totalEntries, color: root.ink, icon: "▤" }
                                ]
                                delegate: Rectangle {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 92
                                    radius: 18
                                    color: root.card
                                    border.color: root.outline
                                    Behavior on color { ColorAnimation { duration: 220 } }
                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.margins: 16
                                        spacing: 12
                                        Rectangle {
                                            width: 38
                                            height: 38
                                            radius: 13
                                            color: Qt.darker(modelData.color, root.darkMode ? 2.3 : 1.0)
                                            opacity: root.darkMode ? 0.55 : 0.12
                                            Text {
                                                anchors.centerIn: parent
                                                text: modelData.icon
                                                color: modelData.color
                                                font.pixelSize: 17
                                                font.weight: Font.Bold
                                            }
                                        }
                                        ColumnLayout {
                                            spacing: 2
                                            Text {
                                                text: modelData.value
                                                color: root.ink
                                                font.pixelSize: 22
                                                font.weight: Font.DemiBold
                                            }
                                            Text {
                                                text: modelData.label
                                                color: root.mutedInk
                                                font.pixelSize: 10
                                            }
                                        }
                                        Item { Layout.fillWidth: true }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 194
                            radius: 20
                            color: root.card
                            border.color: root.outline
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 18
                                spacing: 12
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Workspace setup"
                                        color: root.ink
                                        font.pixelSize: 15
                                        font.weight: Font.DemiBold
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        text: "Files stay on this device"
                                        color: root.mutedInk
                                        font.pixelSize: 10
                                    }
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 5
                                        Text { text: "ENTRIES FILE"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            TextField {
                                                id: entryPath
                                                Layout.fillWidth: true
                                                text: backend.entryFile
                                                selectByMouse: true
                                                onEditingFinished: backend.setEntryFile(text)
                                                color: root.ink
                                                font.pixelSize: 11
                                                background: Rectangle {
                                                    radius: 11
                                                    color: root.field
                                                    border.color: entryPath.activeFocus ? root.accent : root.outline
                                                    Behavior on border.color { ColorAnimation { duration: 140 } }
                                                }
                                            }
                                            Button {
                                                text: "Browse"
                                                onClicked: backend.browseEntryFile()
                                                contentItem: Text {
                                                    text: parent.text
                                                    color: root.ink
                                                    font.pixelSize: 11
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                                background: Rectangle {
                                                    radius: 11
                                                    color: root.raisedCard
                                                    border.color: root.outline
                                                    Behavior on color { ColorAnimation { duration: 140 } }
                                                }
                                            }
                                        }
                                    }
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    ColumnLayout {
                                        Layout.preferredWidth: 180
                                        spacing: 5
                                        Text { text: "BROWSER"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                                        ComboBox {
                                            id: browserChoice
                                            Layout.fillWidth: true
                                            model: backend.browserOptions
                                            currentIndex: model.indexOf(backend.browserName)
                                            onActivated: backend.setBrowserName(currentText)
                                            contentItem: Text {
                                                leftPadding: 12
                                                text: browserChoice.displayText
                                                color: root.ink
                                                font.pixelSize: 11
                                                verticalAlignment: Text.AlignVCenter
                                                elide: Text.ElideRight
                                            }
                                            background: Rectangle {
                                                radius: 11
                                                color: root.field
                                                border.color: browserChoice.activeFocus ? root.accent : root.outline
                                            }
                                        }
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 5
                                        Text { text: "BROWSER EXECUTABLE"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            TextField {
                                                id: browserExecutable
                                                Layout.fillWidth: true
                                                text: backend.browserExecutable
                                                selectByMouse: true
                                                onEditingFinished: backend.setBrowserExecutable(text)
                                                color: root.ink
                                                font.pixelSize: 11
                                                background: Rectangle {
                                                    radius: 11
                                                    color: root.field
                                                    border.color: browserExecutable.activeFocus ? root.accent : root.outline
                                                }
                                            }
                                            Button {
                                                text: "Browse"
                                                onClicked: backend.browseBrowserExecutable()
                                                contentItem: Text {
                                                    text: parent.text
                                                    color: root.ink
                                                    font.pixelSize: 11
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                                background: Rectangle {
                                                    radius: 11
                                                    color: root.raisedCard
                                                    border.color: root.outline
                                                }
                                            }
                                        }
                                    }
                                    Button {
                                        Layout.preferredWidth: 190
                                        Layout.preferredHeight: 42
                                        text: backend.running ? "Starting…" : "Open dedicated browser"
                                        enabled: !backend.running
                                        onClicked: backend.startBrowser()
                                        contentItem: Text {
                                            text: parent.text
                                            color: root.ink
                                            font.pixelSize: 11
                                            font.weight: Font.DemiBold
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: Text.AlignVCenter
                                        }
                                        background: Rectangle {
                                            radius: 12
                                            color: root.raisedCard
                                            border.color: root.outline
                                            Behavior on color { ColorAnimation { duration: 150 } }
                                        }
                                    }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 54
                                radius: 16
                                color: root.card
                                border.color: root.outline
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 14
                                    anchors.rightMargin: 14
                                    spacing: 8
                                    Text {
                                        text: "Max pending rows"
                                        color: root.mutedInk
                                        font.pixelSize: 11
                                    }
                                    TextField {
                                        id: rowLimit
                                        Layout.preferredWidth: 76
                                        Layout.preferredHeight: 36
                                        text: backend.limit
                                        placeholderText: "All"
                                        validator: IntValidator { bottom: 1 }
                                        onTextEdited: backend.setLimit(text)
                                        color: root.ink
                                        horizontalAlignment: Text.AlignHCenter
                                        font.pixelSize: 11
                                        background: Rectangle {
                                            radius: 10
                                            color: root.field
                                            border.color: rowLimit.activeFocus ? root.accent : root.outline
                                        }
                                    }
                                    Item { Layout.fillWidth: true }
                                    Button {
                                        text: "Refresh"
                                        enabled: !backend.running
                                        onClicked: backend.refreshAll()
                                        contentItem: Text {
                                            text: "↻  Refresh"
                                            color: root.ink
                                            font.pixelSize: 11
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: Text.AlignVCenter
                                        }
                                        background: Rectangle {
                                            radius: 11
                                            color: root.raisedCard
                                            border.color: root.outline
                                        }
                                    }
                                    Button {
                                        text: "Submit pending"
                                        enabled: !backend.running && backend.pendingEntries > 0
                                        onClicked: backend.startSubmit()
                                        contentItem: Text {
                                            text: parent.text + "  →"
                                            color: "white"
                                            font.pixelSize: 11
                                            font.weight: Font.DemiBold
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: Text.AlignVCenter
                                        }
                                        background: Rectangle {
                                            radius: 11
                                            color: parent.enabled ? "#B9444E" : "#8D6268"
                                            Behavior on color { ColorAnimation { duration: 150 } }
                                        }
                                    }
                                    Button {
                                        text: "Dry run"
                                        enabled: !backend.running && backend.pendingEntries > 0
                                        onClicked: backend.startDryRun()
                                        contentItem: RowLayout {
                                            spacing: 7
                                            Text {
                                                text: "▷"
                                                color: "white"
                                                font.pixelSize: 13
                                            }
                                            Text {
                                                text: parent.parent.text
                                                color: "white"
                                                font.pixelSize: 11
                                                font.weight: Font.DemiBold
                                            }
                                        }
                                        background: Rectangle {
                                            radius: 11
                                            color: parent.enabled ? "#4D8DFF" : "#7184A5"
                                            Behavior on color { ColorAnimation { duration: 150 } }
                                        }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 365
                            radius: 20
                            color: root.card
                            border.color: root.outline
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 10
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Evidence entries"
                                        color: root.ink
                                        font.pixelSize: 15
                                        font.weight: Font.DemiBold
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        text: backend.entriesSummary
                                        color: root.mutedInk
                                        font.pixelSize: 10
                                    }
                                }
                                ListView {
                                    id: entriesList
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    clip: true
                                    spacing: 8
                                    model: backend.entriesModel
                                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                                    delegate: Rectangle {
                                        required property string entryDate
                                        required property string duration
                                        required property string evidenceType
                                        required property string evidenceName
                                        required property string description
                                        required property string status
                                        width: entriesList.width - 6
                                        height: 82
                                        radius: 14
                                        color: root.raisedCard
                                        border.color: root.outline
                                        scale: entryHover.containsMouse ? 1.004 : 1.0
                                        Behavior on scale {
                                            NumberAnimation { duration: 140; easing.type: Easing.OutCubic }
                                        }
                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.margins: 12
                                            spacing: 12
                                            Rectangle {
                                                Layout.preferredWidth: 38
                                                Layout.preferredHeight: 38
                                                radius: 13
                                                color: status === "Pending" ? "#244D8DFF"
                                                     : status === "Confirmed" ? "#2433B88A"
                                                     : status === "Duplicate" ? "#248B96A8"
                                                     : "#24D49C43"
                                                Text {
                                                    anchors.centerIn: parent
                                                    text: status === "Confirmed" ? "✓"
                                                          : status === "Pending" ? "◷"
                                                          : status === "Duplicate" ? "↻" : "!"
                                                    color: status === "Pending" ? root.accent
                                                           : status === "Confirmed" ? root.green
                                                           : status === "Duplicate" ? root.mutedInk
                                                           : root.amber
                                                    font.pixelSize: 15
                                                    font.weight: Font.Bold
                                                }
                                            }
                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                spacing: 3
                                                RowLayout {
                                                    Layout.fillWidth: true
                                                    Text {
                                                        text: evidenceName
                                                        color: root.ink
                                                        font.pixelSize: 12
                                                        font.weight: Font.DemiBold
                                                        elide: Text.ElideRight
                                                        Layout.fillWidth: true
                                                    }
                                                    Rectangle {
                                                        radius: 9
                                                        color: status === "Pending" ? "#244D8DFF"
                                                             : status === "Confirmed" ? "#2433B88A"
                                                             : status === "Duplicate" ? "#248B96A8"
                                                             : "#24D49C43"
                                                        implicitWidth: statusLabel.implicitWidth + 16
                                                        implicitHeight: 22
                                                        Text {
                                                            id: statusLabel
                                                            anchors.centerIn: parent
                                                            text: status
                                                            color: status === "Pending" ? root.accent
                                                                   : status === "Confirmed" ? root.green
                                                                   : status === "Duplicate" ? root.mutedInk
                                                                   : root.amber
                                                            font.pixelSize: 9
                                                            font.weight: Font.DemiBold
                                                        }
                                                    }
                                                }
                                                Text {
                                                    text: evidenceType + "   ·   " + entryDate + "   ·   " + duration
                                                    color: root.mutedInk
                                                    font.pixelSize: 10
                                                    elide: Text.ElideRight
                                                    Layout.fillWidth: true
                                                }
                                                Text {
                                                    text: description
                                                    color: root.mutedInk
                                                    font.pixelSize: 10
                                                    elide: Text.ElideRight
                                                    maximumLineCount: 1
                                                    Layout.fillWidth: true
                                                }
                                            }
                                        }
                                        HoverHandler { id: entryHover }
                                    }
                                    Text {
                                        anchors.centerIn: parent
                                        visible: entriesList.count === 0
                                        text: "Your entries will appear here."
                                        color: root.mutedInk
                                        font.pixelSize: 12
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 154
                            radius: 20
                            color: root.card
                            border.color: root.outline
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 15
                                spacing: 8
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Activity"
                                        color: root.ink
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        Layout.fillWidth: true
                                    }
                                    Rectangle {
                                        width: 7
                                        height: 7
                                        radius: 4
                                        color: backend.running ? root.amber : root.green
                                    }
                                    Text {
                                        text: backend.running ? "In progress" : "Ready"
                                        color: root.mutedInk
                                        font.pixelSize: 10
                                    }
                                }
                                TextArea {
                                    id: activityText
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    text: backend.activityLog
                                    readOnly: true
                                    wrapMode: TextEdit.Wrap
                                    selectByMouse: true
                                    color: root.mutedInk
                                    font.pixelSize: 10
                                    background: Rectangle {
                                        radius: 11
                                        color: root.field
                                    }
                                    onTextChanged: cursorPosition = length
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            Layout.bottomMargin: 12
                            text: "Dry run never saves  ·  Submissions require typing YES  ·  Login and CAPTCHA stay in your hands"
                            color: root.mutedInk
                            font.pixelSize: 10
                            horizontalAlignment: Text.AlignHCenter
                        }
                    }
                }
            }
        }
    }

    Component {
        id: historyPage
        Item {
            ColumnLayout {
                anchors.fill: parent
                spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 64
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "A clear record of your progress."
                            color: root.ink
                            font.pixelSize: 26
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: "Review confirmed submissions, batches and older records."
                            color: root.mutedInk
                            font.pixelSize: 12
                        }
                    }
                    Button {
                        text: "Refresh history"
                        onClicked: backend.refreshHistory()
                        contentItem: Text {
                            text: "↻  Refresh"
                            color: root.ink
                            font.pixelSize: 11
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle {
                            radius: 12
                            color: root.card
                            border.color: root.outline
                        }
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 108
                    radius: 20
                    color: root.card
                    border.color: root.outline
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 10
                        ColumnLayout {
                            Layout.preferredWidth: 180
                            spacing: 5
                            Text { text: "FROM"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                            ComboBox {
                                id: dateFrom
                                Layout.fillWidth: true
                                model: backend.historyDates
                                onActivated: applyFilters()
                            }
                        }
                        ColumnLayout {
                            Layout.preferredWidth: 180
                            spacing: 5
                            Text { text: "TO"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                            ComboBox {
                                id: dateTo
                                Layout.fillWidth: true
                                model: backend.historyDates
                                onActivated: applyFilters()
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 5
                            Text { text: "BATCH"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                            ComboBox {
                                id: batchFilter
                                Layout.fillWidth: true
                                model: backend.historyBatches
                                onActivated: applyFilters()
                            }
                        }
                        ColumnLayout {
                            Layout.preferredWidth: 190
                            spacing: 5
                            Text { text: "SORT BY"; color: root.mutedInk; font.pixelSize: 9; font.letterSpacing: 1.1 }
                            ComboBox {
                                id: historySort
                                Layout.fillWidth: true
                                model: [
                                    "Submitted at", "Batch", "Status", "Evidence date",
                                    "Hours", "Evidence type", "Evidence name", "Description"
                                ]
                                onActivated: applyFilters()
                            }
                        }
                        Switch {
                            id: sortDescending
                            checked: true
                            text: checked ? "Newest first" : "Oldest first"
                            onToggled: applyFilters()
                        }
                        Button {
                            text: "Clear"
                            onClicked: {
                                dateFrom.currentIndex = 0
                                dateTo.currentIndex = 0
                                batchFilter.currentIndex = 0
                                historySort.currentIndex = 0
                                sortDescending.checked = true
                                backend.clearHistoryFilters()
                            }
                            contentItem: Text {
                                text: "Clear"
                                color: root.ink
                                font.pixelSize: 11
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            background: Rectangle {
                                radius: 11
                                color: root.raisedCard
                                border.color: root.outline
                            }
                        }
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 20
                    color: root.card
                    border.color: root.outline
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 18
                        spacing: 12
                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "Submission timeline"
                                color: root.ink
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                Layout.fillWidth: true
                            }
                            Text {
                                text: backend.historySummary
                                color: root.mutedInk
                                font.pixelSize: 10
                            }
                        }
                        ListView {
                            id: historyList
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            spacing: 8
                            model: backend.historyModel
                            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                            delegate: Rectangle {
                                required property int index
                                required property string submittedAt
                                required property string batch
                                required property string status
                                required property string entryDate
                                required property string duration
                                required property string evidenceType
                                required property string evidenceName
                                required property string description
                                width: historyList.width - 6
                                height: 106
                                radius: 14
                                color: root.raisedCard
                                border.color: root.outline
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.margins: 14
                                    spacing: 14
                                    Rectangle {
                                        Layout.preferredWidth: 40
                                        Layout.preferredHeight: 40
                                        radius: 14
                                        color: status.indexOf("Review") === 0
                                               ? "#24D49C43" : "#2433B88A"
                                        Text {
                                            anchors.centerIn: parent
                                            text: status.indexOf("Review") === 0 ? "!" : "✓"
                                            color: status.indexOf("Review") === 0
                                                   ? root.amber : root.green
                                            font.pixelSize: 15
                                            font.weight: Font.Bold
                                        }
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text {
                                                text: evidenceName
                                                color: root.ink
                                                font.pixelSize: 12
                                                font.weight: Font.DemiBold
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                            }
                                            Text {
                                                text: status
                                                color: status.indexOf("Review") === 0
                                                       ? root.amber : root.green
                                                font.pixelSize: 10
                                                font.weight: Font.DemiBold
                                            }
                                        }
                                        Text {
                                            text: evidenceType + "   ·   " + entryDate + "   ·   " + duration
                                            color: root.mutedInk
                                            font.pixelSize: 10
                                        }
                                        Text {
                                            text: "Submitted " + submittedAt + "   ·   " + batch
                                            color: root.mutedInk
                                            font.pixelSize: 10
                                        }
                                        Text {
                                            text: description
                                            color: root.mutedInk
                                            font.pixelSize: 10
                                            elide: Text.ElideRight
                                            maximumLineCount: 1
                                            Layout.fillWidth: true
                                        }
                                    }
                                    Button {
                                        text: "Details"
                                        onClicked: backend.showHistoryDetail(index)
                                        contentItem: Text {
                                            text: "Details  →"
                                            color: root.accent
                                            font.pixelSize: 10
                                            font.weight: Font.DemiBold
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: Text.AlignVCenter
                                        }
                                        background: Rectangle {
                                            radius: 10
                                            color: root.field
                                            border.color: root.outline
                                        }
                                    }
                                }
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: historyList.count === 0
                                text: "No submission records match these filters."
                                color: root.mutedInk
                                font.pixelSize: 12
                            }
                        }
                    }
                }
            }

            function applyFilters() {
                backend.filterHistory(
                    dateFrom.currentText,
                    dateTo.currentText,
                    batchFilter.currentText,
                    historySort.currentIndex,
                    sortDescending.checked
                )
            }
        }
    }

    Popup {
        id: submitPopup
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 48, 650)
        height: Math.min(root.height - 48, 650)
        modal: true
        focus: true
        closePolicy: Popup.NoAutoClose
        property bool answered: false
        onOpened: answered = false
        onClosed: {
            if (!answered)
                backend.completeConfirmation(false)
        }
        background: Rectangle {
            radius: 24
            color: root.darkMode ? "#F01A263B" : "#F8FFFFFF"
            border.color: root.outline
        }
        contentItem: ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "Confirm submission"
                color: root.ink
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
            Text {
                text: "Review each row before continuing."
                color: root.mutedInk
                font.pixelSize: 11
            }
            TextArea {
                id: confirmationDetails
                Layout.fillWidth: true
                Layout.fillHeight: true
                readOnly: true
                wrapMode: TextEdit.Wrap
                text: ""
                color: root.ink
                font.pixelSize: 11
                background: Rectangle {
                    radius: 13
                    color: root.field
                    border.color: root.outline
                }
            }
            Text {
                text: "Type YES to authorize saving these entries."
                color: root.mutedInk
                font.pixelSize: 11
            }
            TextField {
                id: confirmationCode
                Layout.fillWidth: true
                placeholderText: "Type YES"
                color: root.ink
                font.pixelSize: 12
                background: Rectangle {
                    radius: 12
                    color: root.field
                    border.color: confirmationCode.activeFocus ? root.accent : root.outline
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Cancel"
                    onClicked: submitPopup.finish(false)
                    contentItem: Text {
                        text: "Cancel"
                        color: root.ink
                        font.pixelSize: 11
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 11
                        color: root.field
                        border.color: root.outline
                    }
                }
                Button {
                    text: "Submit"
                    enabled: confirmationCode.text.trim() === "YES"
                    onClicked: submitPopup.finish(true)
                    contentItem: Text {
                        text: "Submit"
                        color: "white"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 11
                        color: parent.enabled ? "#B9444E" : "#8D6268"
                    }
                }
            }
        }
        function finish(confirmed) {
            answered = true
            backend.completeConfirmation(confirmed)
            close()
        }
    }

    Popup {
        id: reviewPopup
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 48, 470)
        height: 250
        modal: true
        focus: true
        property bool answered: false
        onOpened: answered = false
        onClosed: {
            if (!answered)
                backend.completeReview()
        }
        background: Rectangle {
            radius: 24
            color: root.darkMode ? "#F01A263B" : "#F8FFFFFF"
            border.color: root.outline
        }
        contentItem: ColumnLayout {
            anchors.fill: parent
            spacing: 14
            Text {
                text: "Dry run ready"
                color: root.ink
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
            Text {
                id: reviewMessage
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.mutedInk
                font.pixelSize: 12
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Continue"
                    onClicked: reviewPopup.finish()
                    contentItem: Text {
                        text: "Continue"
                        color: "white"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 11
                        color: root.accent
                    }
                }
            }
        }
        function finish() {
            answered = true
            backend.completeReview()
            close()
        }
    }

    Popup {
        id: alertPopup
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 48, 480)
        height: 240
        modal: true
        focus: true
        background: Rectangle {
            radius: 24
            color: root.darkMode ? "#F01A263B" : "#F8FFFFFF"
            border.color: root.outline
        }
        contentItem: ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                id: alertHeading
                text: "Notice"
                color: root.ink
                font.pixelSize: 19
                font.weight: Font.DemiBold
            }
            Text {
                id: alertMessage
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.mutedInk
                font.pixelSize: 11
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "OK"
                    onClicked: alertPopup.close()
                    contentItem: Text {
                        text: "Got it"
                        color: "white"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 11
                        color: root.accent
                    }
                }
            }
        }
    }

    Popup {
        id: detailPopup
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 48, 540)
        height: Math.min(root.height - 48, 540)
        modal: true
        focus: true
        background: Rectangle {
            radius: 24
            color: root.darkMode ? "#F01A263B" : "#F8FFFFFF"
            border.color: root.outline
        }
        contentItem: ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "Submission details"
                color: root.ink
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
            TextArea {
                Layout.fillWidth: true
                Layout.fillHeight: true
                text: backend.historyDetail
                readOnly: true
                wrapMode: TextEdit.Wrap
                color: root.ink
                font.pixelSize: 11
                background: Rectangle {
                    radius: 13
                    color: root.field
                    border.color: root.outline
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Close"
                    onClicked: detailPopup.close()
                }
            }
        }
    }

    Popup {
        id: licensePopup
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 48, 520)
        height: 300
        modal: true
        focus: true
        background: Rectangle {
            radius: 24
            color: root.darkMode ? "#F01A263B" : "#F8FFFFFF"
            border.color: root.outline
        }
        contentItem: ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Text {
                text: "About and licenses"
                color: root.ink
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: "Auto OTJ Logger uses PySide6, Shiboken and Qt. The applicable license text and exact-version source links are included in THIRD_PARTY_NOTICES.txt and the licenses folder beside the app."
                color: root.mutedInk
                font.pixelSize: 12
            }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: "Keep the _internal folder with the executable. It contains the separate Qt runtime libraries."
                color: root.mutedInk
                font.pixelSize: 12
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Close"
                    onClicked: licensePopup.close()
                    contentItem: Text {
                        text: "Close"
                        color: "white"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 11
                        color: root.accent
                    }
                }
            }
        }
    }

    Connections {
        target: backend
        function onConfirmationRequested(message) {
            confirmationDetails.text = message
            confirmationCode.clear()
            submitPopup.open()
        }
        function onReviewRequested(message) {
            reviewMessage.text = message
            reviewPopup.open()
        }
        function onAlertRaised(title, message) {
            alertHeading.text = title
            alertMessage.text = message
            alertPopup.open()
        }
        function onHistoryDetailChanged() {
            detailPopup.open()
        }
    }
}
