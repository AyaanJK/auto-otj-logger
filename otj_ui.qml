import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: root
    objectName: "mainWindow"
    width: 1440
    height: 960
    minimumWidth: 1080
    minimumHeight: 700
    visible: true
    visibility: Window.Maximized
    title: "Auto OTJ Logger"

    property bool darkMode: backend.theme === "dark"
    property bool micaEnabled: backend.micaEnabled
    property string activePage: "logger"
    readonly property color windowSurface: darkMode ? "#202020" : "#F3F3F3"
    readonly property color panelSurface: darkMode ? "#2B2B2B" : "#FFFFFF"
    readonly property color secondarySurface: darkMode ? "#303030" : "#FAFAFA"
    readonly property color borderColor: darkMode ? "#414141" : "#E5E5E5"
    readonly property color primaryText: darkMode ? "#F5F5F5" : "#1A1A1A"
    readonly property color secondaryText: darkMode ? "#C5C5C5" : "#616161"
    readonly property color accent: "#0F6CBD"
    readonly property color positive: darkMode ? "#6CCB8E" : "#107C10"
    readonly property color warning: darkMode ? "#F6C56F" : "#9D5D00"
    readonly property color negative: darkMode ? "#F28B82" : "#C42B1C"

    color: micaEnabled ? "transparent" : windowSurface
    palette.window: windowSurface
    palette.windowText: primaryText
    palette.base: panelSurface
    palette.alternateBase: secondarySurface
    palette.text: primaryText
    palette.button: panelSurface
    palette.buttonText: primaryText
    palette.highlight: accent
    palette.highlightedText: "white"
    palette.placeholderText: secondaryText

    onClosing: function(close) {
        if (backend.running) {
            close.accepted = false
            backend.warnCloseDuringRun()
        }
    }

    background: Rectangle {
        color: root.micaEnabled
               ? (root.darkMode ? "#D6202020" : "#E6F3F3F3")
               : root.windowSurface
    }

    function statusColor(status) {
        if (status === "Pending")
            return root.accent
        if (status.indexOf("Confirmed") === 0)
            return root.positive
        if (status === "Duplicate")
            return root.secondaryText
        return root.warning
    }

    function statusSurface(status) {
        if (status === "Pending")
            return root.darkMode ? "#263B78A8" : "#E8F0FA"
        if (status.indexOf("Confirmed") === 0)
            return root.darkMode ? "#263B8050" : "#E9F5EC"
        if (status === "Duplicate")
            return root.darkMode ? "#263F3F3F" : "#F0F0F0"
        return root.darkMode ? "#265F4A24" : "#FFF4E5"
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 18

        Rectangle {
            id: sidebar
            Layout.preferredWidth: 244
            Layout.fillHeight: true
            radius: 10
            color: root.panelSurface
            border.color: root.borderColor

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Rectangle {
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 40
                        radius: 8
                        color: root.accent
                        Label {
                            anchors.centerIn: parent
                            text: "OTJ"
                            color: "white"
                            font.bold: true
                            font.pointSize: 10
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Label {
                            Layout.fillWidth: true
                            text: "Auto OTJ Logger"
                            color: root.primaryText
                            font.pointSize: 12
                            font.bold: true
                        }
                        Label {
                            Layout.fillWidth: true
                            text: "OFF-THE-JOB LEARNING"
                            color: root.secondaryText
                            font.pointSize: 8
                            elide: Text.ElideRight
                        }
                    }
                }

                Label {
                    Layout.topMargin: 8
                    text: "Workspace"
                    color: root.secondaryText
                    font.pointSize: 9
                    font.bold: true
                }

                Button {
                    objectName: "loggerNavigationButton"
                    Layout.fillWidth: true
                    text: "Logger"
                    checkable: true
                    checked: root.activePage === "logger"
                    highlighted: checked
                    onClicked: root.activePage = "logger"
                }
                Button {
                    objectName: "historyNavigationButton"
                    Layout.fillWidth: true
                    text: "Submission history"
                    checkable: true
                    checked: root.activePage === "history"
                    highlighted: checked
                    onClicked: root.activePage = "history"
                }

                Item { Layout.fillHeight: true }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: root.borderColor
                }

                Label {
                    text: "Appearance"
                    color: root.secondaryText
                    font.pointSize: 9
                    font.bold: true
                }
                Switch {
                    id: themeSwitch
                    objectName: "themeSwitch"
                    Layout.fillWidth: true
                    text: checked ? "Dark mode" : "Light mode"
                    checked: root.darkMode
                    onToggled: backend.setTheme(checked ? "dark" : "light")
                }
                Button {
                    Layout.fillWidth: true
                    text: "About and licenses"
                    onClicked: licenseDialog.open()
                }
                Label {
                    Layout.fillWidth: true
                    text: "Your files stay on this device."
                    color: root.secondaryText
                    font.pointSize: 9
                    wrapMode: Text.Wrap
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 56

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label {
                        text: "Auto OTJ Logger"
                        color: root.primaryText
                        font.pointSize: 22
                        font.bold: true
                    }
                    Label {
                        text: root.activePage === "logger"
                              ? "Prepare and review your off-the-job evidence."
                              : "Review confirmed entries and submission details."
                        color: root.secondaryText
                        font.pointSize: 11
                    }
                }

                Rectangle {
                    radius: 8
                    color: root.panelSurface
                    border.color: root.borderColor
                    Layout.preferredWidth: 112
                    Layout.preferredHeight: 36
                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 8
                        Rectangle {
                            Layout.preferredWidth: 8
                            Layout.preferredHeight: 8
                            radius: 4
                            color: backend.running ? root.warning : root.positive
                        }
                        Label {
                            text: backend.running ? "Working" : "Ready"
                            color: root.primaryText
                            font.pointSize: 10
                        }
                    }
                }
            }

            StackLayout {
                id: pageStack
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: root.activePage === "logger" ? 0 : 1

                Item {
                    id: loggerPage

                    ScrollView {
                        id: loggerScroll
                        objectName: "loggerScroll"
                        anchors.fill: parent
                        clip: true
                        contentWidth: availableWidth
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        ColumnLayout {
                            objectName: "loggerScrollContent"
                            width: loggerScroll.availableWidth
                            spacing: 16

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.topMargin: 4
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Label {
                                        text: "Your learning, well logged."
                                        color: root.primaryText
                                        font.pointSize: 20
                                        font.bold: true
                                    }
                                    Label {
                                        text: "Prepare, review and safely record your evidence."
                                        color: root.secondaryText
                                        font.pointSize: 11
                                    }
                                }
                                Label {
                                    text: "Private workspace"
                                    color: root.secondaryText
                                    font.pointSize: 10
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12

                                Repeater {
                                    model: [
                                        { label: "Pending", value: backend.pendingEntries },
                                        { label: "Logged", value: backend.confirmedEntries },
                                        { label: "Needs review", value: backend.reviewEntries },
                                        { label: "Total entries", value: backend.totalEntries }
                                    ]
                                    delegate: Rectangle {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 92
                                        radius: 8
                                        color: root.panelSurface
                                        border.color: root.borderColor
                                        ColumnLayout {
                                            anchors.fill: parent
                                            anchors.margins: 16
                                            spacing: 4
                                            Label {
                                                text: modelData.value
                                                color: root.primaryText
                                                font.pointSize: 20
                                                font.bold: true
                                            }
                                            Label {
                                                text: modelData.label
                                                color: root.secondaryText
                                                font.pointSize: 10
                                            }
                                        }
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 258
                                radius: 8
                                color: root.panelSurface
                                border.color: root.borderColor

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 20
                                    spacing: 14

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            Layout.fillWidth: true
                                            text: "Workspace setup"
                                            color: root.primaryText
                                            font.pointSize: 16
                                            font.bold: true
                                        }
                                        Label {
                                            text: "CSV or Excel workbook"
                                            color: root.secondaryText
                                            font.pointSize: 10
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        Label {
                                            text: "Entries file"
                                            color: root.primaryText
                                            font.pointSize: 10
                                        }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            TextField {
                                                id: entryPath
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 40
                                                text: backend.entryFile
                                                selectByMouse: true
                                                onEditingFinished: backend.setEntryFile(text)
                                            }
                                            Button {
                                                text: "Browse..."
                                                onClicked: backend.browseEntryFile()
                                            }
                                        }
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 16

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 6
                                            Label {
                                                text: "Browser"
                                                color: root.primaryText
                                                font.pointSize: 10
                                            }
                                            ComboBox {
                                                id: browserChoice
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 40
                                                model: backend.browserOptions
                                                currentIndex: model.indexOf(backend.browserName)
                                                onActivated: backend.setBrowserName(currentText)
                                            }
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 6
                                            Label {
                                                text: "Browser executable"
                                                color: root.primaryText
                                                font.pointSize: 10
                                            }
                                            RowLayout {
                                                Layout.fillWidth: true
                                                TextField {
                                                    id: browserExecutable
                                                    Layout.fillWidth: true
                                                    Layout.preferredHeight: 40
                                                    text: backend.browserExecutable
                                                    selectByMouse: true
                                                    onEditingFinished: backend.setBrowserExecutable(text)
                                                }
                                                Button {
                                                    text: "Browse..."
                                                    onClicked: backend.browseBrowserExecutable()
                                                }
                                            }
                                        }
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Item { Layout.fillWidth: true }
                                        Button {
                                            text: backend.running
                                                  ? "Starting browser..."
                                                  : "Open dedicated browser"
                                            enabled: !backend.running
                                            onClicked: backend.startBrowser()
                                            highlighted: true
                                        }
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 64
                                radius: 8
                                color: root.panelSurface
                                border.color: root.borderColor
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 16
                                    anchors.rightMargin: 16
                                    spacing: 10
                                    Label {
                                        text: "Max pending rows"
                                        color: root.primaryText
                                        font.pointSize: 10
                                    }
                                    TextField {
                                        id: rowLimit
                                        Layout.preferredWidth: 104
                                        Layout.preferredHeight: 40
                                        text: backend.limit
                                        placeholderText: "All"
                                        validator: IntValidator { bottom: 1 }
                                        onTextEdited: backend.setLimit(text)
                                        horizontalAlignment: TextInput.AlignHCenter
                                    }
                                    Item { Layout.fillWidth: true }
                                    Button {
                                        text: "Refresh"
                                        enabled: !backend.running
                                        onClicked: backend.refreshAll()
                                    }
                                    Button {
                                        text: "Submit pending..."
                                        enabled: !backend.running && backend.pendingEntries > 0
                                        onClicked: backend.startSubmit()
                                    }
                                    Button {
                                        text: "Dry run"
                                        enabled: !backend.running && backend.pendingEntries > 0
                                        onClicked: backend.startDryRun()
                                        highlighted: true
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 390
                                radius: 8
                                color: root.panelSurface
                                border.color: root.borderColor

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 18
                                    spacing: 12

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            Layout.fillWidth: true
                                            text: "Evidence entries"
                                            color: root.primaryText
                                            font.pointSize: 16
                                            font.bold: true
                                        }
                                        Label {
                                            text: backend.entriesSummary
                                            color: root.secondaryText
                                            font.pointSize: 10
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
                                            width: entriesList.width - 8
                                            height: 94
                                            radius: 6
                                            color: root.secondarySurface
                                            border.color: root.borderColor

                                            RowLayout {
                                                anchors.fill: parent
                                                anchors.margins: 14
                                                spacing: 14
                                                ColumnLayout {
                                                    Layout.fillWidth: true
                                                    spacing: 4
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: evidenceName
                                                        color: root.primaryText
                                                        font.pointSize: 11
                                                        font.bold: true
                                                        elide: Text.ElideRight
                                                    }
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: evidenceType + "   |   " + entryDate + "   |   " + duration
                                                        color: root.secondaryText
                                                        font.pointSize: 10
                                                        elide: Text.ElideRight
                                                    }
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: description
                                                        color: root.secondaryText
                                                        font.pointSize: 10
                                                        elide: Text.ElideRight
                                                    }
                                                }
                                                Rectangle {
                                                    Layout.preferredWidth: 132
                                                    Layout.preferredHeight: 32
                                                    radius: 6
                                                    color: root.statusSurface(status)
                                                    Label {
                                                        anchors.centerIn: parent
                                                        text: status
                                                        color: root.statusColor(status)
                                                        font.pointSize: 9
                                                    }
                                                }
                                            }
                                        }

                                        Label {
                                            anchors.centerIn: parent
                                            visible: entriesList.count === 0
                                            text: "Your entries will appear here."
                                            color: root.secondaryText
                                            font.pointSize: 11
                                        }
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 190
                                radius: 8
                                color: root.panelSurface
                                border.color: root.borderColor
                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 18
                                    spacing: 10
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            Layout.fillWidth: true
                                            text: "Activity"
                                            color: root.primaryText
                                            font.pointSize: 15
                                            font.bold: true
                                        }
                                        Label {
                                            text: backend.running ? "In progress" : "Ready"
                                            color: backend.running ? root.warning : root.positive
                                            font.pointSize: 10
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
                                        font.pointSize: 10
                                        onTextChanged: cursorPosition = length
                                    }
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.bottomMargin: 12
                                text: "Dry runs never save. Submissions require typing YES. You handle login and CAPTCHA."
                                color: root.secondaryText
                                font.pointSize: 10
                                horizontalAlignment: Text.AlignHCenter
                            }
                        }
                    }
                }

                Item {
                    id: historyPage

                    function applyFilters() {
                        backend.filterHistory(
                            dateFrom.currentText,
                            dateTo.currentText,
                            batchFilter.currentText,
                            historySort.currentIndex,
                            sortDescending.checked
                        )
                    }

                    ScrollView {
                        id: historyScroll
                        anchors.fill: parent
                        clip: true
                        contentWidth: availableWidth
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        ColumnLayout {
                            width: historyScroll.availableWidth
                            spacing: 16

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.topMargin: 4
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Label {
                                        text: "Submission history"
                                        color: root.primaryText
                                        font.pointSize: 20
                                        font.bold: true
                                    }
                                    Label {
                                        text: "Filter and review your recorded submissions."
                                        color: root.secondaryText
                                        font.pointSize: 11
                                    }
                                }
                                Button {
                                    text: "Refresh"
                                    onClicked: backend.refreshHistory()
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 174
                                radius: 8
                                color: root.panelSurface
                                border.color: root.borderColor
                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 18
                                    spacing: 12
                                    Label {
                                        text: "Filter history"
                                        color: root.primaryText
                                        font.pointSize: 15
                                        font.bold: true
                                    }
                                    GridLayout {
                                        Layout.fillWidth: true
                                        columns: 4
                                        columnSpacing: 14
                                        rowSpacing: 8

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Label { text: "From date"; color: root.secondaryText; font.pointSize: 9 }
                                            ComboBox {
                                                id: dateFrom
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 40
                                                model: backend.historyDates
                                                onActivated: historyPage.applyFilters()
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Label { text: "To date"; color: root.secondaryText; font.pointSize: 9 }
                                            ComboBox {
                                                id: dateTo
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 40
                                                model: backend.historyDates
                                                onActivated: historyPage.applyFilters()
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Label { text: "Batch"; color: root.secondaryText; font.pointSize: 9 }
                                            ComboBox {
                                                id: batchFilter
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 40
                                                model: backend.historyBatches
                                                onActivated: historyPage.applyFilters()
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Label { text: "Sort by"; color: root.secondaryText; font.pointSize: 9 }
                                            ComboBox {
                                                id: historySort
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 40
                                                model: [
                                                    "Submitted at", "Batch", "Status", "Evidence date",
                                                    "Hours", "Evidence type", "Evidence name", "Description"
                                                ]
                                                onActivated: historyPage.applyFilters()
                                            }
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Switch {
                                            id: sortDescending
                                            checked: true
                                            text: checked ? "Newest first" : "Oldest first"
                                            onToggled: historyPage.applyFilters()
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button {
                                            text: "Clear filters"
                                            onClicked: {
                                                dateFrom.currentIndex = 0
                                                dateTo.currentIndex = 0
                                                batchFilter.currentIndex = 0
                                                historySort.currentIndex = 0
                                                sortDescending.checked = true
                                                backend.clearHistoryFilters()
                                            }
                                        }
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 500
                                radius: 8
                                color: root.panelSurface
                                border.color: root.borderColor
                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 18
                                    spacing: 12
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            Layout.fillWidth: true
                                            text: "Submission timeline"
                                            color: root.primaryText
                                            font.pointSize: 16
                                            font.bold: true
                                        }
                                        Label {
                                            text: backend.historySummary
                                            color: root.secondaryText
                                            font.pointSize: 10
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
                                            width: historyList.width - 8
                                            height: 112
                                            radius: 6
                                            color: root.secondarySurface
                                            border.color: root.borderColor
                                            RowLayout {
                                                anchors.fill: parent
                                                anchors.margins: 16
                                                spacing: 14
                                                ColumnLayout {
                                                    Layout.fillWidth: true
                                                    spacing: 4
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: evidenceName
                                                        color: root.primaryText
                                                        font.pointSize: 11
                                                        font.bold: true
                                                        elide: Text.ElideRight
                                                    }
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: evidenceType + "   |   " + entryDate + "   |   " + duration
                                                        color: root.secondaryText
                                                        font.pointSize: 10
                                                    }
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: "Submitted " + submittedAt + "   |   " + batch
                                                        color: root.secondaryText
                                                        font.pointSize: 10
                                                    }
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: description
                                                        color: root.secondaryText
                                                        font.pointSize: 10
                                                        elide: Text.ElideRight
                                                    }
                                                }
                                                Rectangle {
                                                    Layout.preferredWidth: 148
                                                    Layout.preferredHeight: 32
                                                    radius: 6
                                                    color: root.statusSurface(status)
                                                    Label {
                                                        anchors.centerIn: parent
                                                        text: status
                                                        color: root.statusColor(status)
                                                        font.pointSize: 9
                                                    }
                                                }
                                                Button {
                                                    text: "Details"
                                                    onClicked: backend.showHistoryDetail(index)
                                                }
                                            }
                                        }
                                        Label {
                                            anchors.centerIn: parent
                                            visible: historyList.count === 0
                                            text: "No submission records match these filters."
                                            color: root.secondaryText
                                            font.pointSize: 11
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

    Dialog {
        id: submitDialog
        title: "Confirm submission"
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 64, 680)
        height: Math.min(root.height - 64, 680)
        modal: true
        focus: true
        closePolicy: Popup.NoAutoClose
        property bool answered: false
        onOpened: answered = false
        onClosed: {
            if (!answered)
                backend.completeConfirmation(false)
        }
        contentItem: ColumnLayout {
            spacing: 12
            Label {
                Layout.fillWidth: true
                text: "Review these entries before continuing."
                color: root.secondaryText
                wrapMode: Text.Wrap
            }
            TextArea {
                id: confirmationDetails
                Layout.fillWidth: true
                Layout.fillHeight: true
                readOnly: true
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                font.pointSize: 10
            }
            Label {
                text: "Type YES to authorize saving these entries."
                color: root.secondaryText
            }
            TextField {
                id: confirmationCode
                Layout.fillWidth: true
                placeholderText: "Type YES"
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Cancel"
                    onClicked: submitDialog.finish(false)
                }
                Button {
                    text: "Submit"
                    highlighted: true
                    enabled: confirmationCode.text.trim() === "YES"
                    onClicked: submitDialog.finish(true)
                }
            }
        }
        function finish(confirmed) {
            answered = true
            backend.completeConfirmation(confirmed)
            close()
        }
    }

    Dialog {
        id: reviewDialog
        title: "Dry run ready"
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 64, 500)
        height: 260
        modal: true
        focus: true
        property bool answered: false
        onOpened: answered = false
        onClosed: {
            if (!answered)
                backend.completeReview()
        }
        contentItem: ColumnLayout {
            Label {
                id: reviewMessage
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.secondaryText
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Continue"
                    highlighted: true
                    onClicked: {
                        reviewDialog.answered = true
                        backend.completeReview()
                        reviewDialog.close()
                    }
                }
            }
        }
    }

    Dialog {
        id: alertDialog
        title: alertHeading.text
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 64, 500)
        height: 240
        modal: true
        focus: true
        contentItem: ColumnLayout {
            Label {
                id: alertHeading
                text: "Notice"
                color: root.primaryText
                font.pointSize: 15
                font.bold: true
            }
            Label {
                id: alertMessage
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: root.secondaryText
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "OK"
                    highlighted: true
                    onClicked: alertDialog.close()
                }
            }
        }
    }

    Dialog {
        id: detailDialog
        title: "Submission details"
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 64, 560)
        height: Math.min(root.height - 64, 560)
        modal: true
        focus: true
        contentItem: ColumnLayout {
            TextArea {
                Layout.fillWidth: true
                Layout.fillHeight: true
                text: backend.historyDetail
                readOnly: true
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                font.pointSize: 10
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Close"
                    onClicked: detailDialog.close()
                }
            }
        }
    }

    Dialog {
        id: licenseDialog
        title: "About and licenses"
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 64, 560)
        height: 330
        modal: true
        focus: true
        contentItem: ColumnLayout {
            Label {
                Layout.fillWidth: true
                text: "Auto OTJ Logger uses PySide6, Shiboken and Qt."
                color: root.primaryText
                font.pointSize: 13
                font.bold: true
                wrapMode: Text.Wrap
            }
            Label {
                Layout.fillWidth: true
                text: "The applicable license text and exact-version source links are included in THIRD_PARTY_NOTICES.txt and the licenses folder beside the app."
                color: root.secondaryText
                wrapMode: Text.Wrap
            }
            Label {
                Layout.fillWidth: true
                text: "Keep the _internal folder beside the executable. It contains the separate Qt runtime libraries."
                color: root.secondaryText
                wrapMode: Text.Wrap
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Close"
                    highlighted: true
                    onClicked: licenseDialog.close()
                }
            }
        }
    }

    Connections {
        target: backend
        function onConfirmationRequested(message) {
            confirmationDetails.text = message
            confirmationCode.clear()
            submitDialog.open()
        }
        function onReviewRequested(message) {
            reviewMessage.text = message
            reviewDialog.open()
        }
        function onAlertRaised(title, message) {
            alertHeading.text = title
            alertMessage.text = message
            alertDialog.open()
        }
        function onHistoryDetailChanged() {
            detailDialog.open()
        }
    }
}
