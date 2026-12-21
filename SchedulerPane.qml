pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import qs.Commons as Commons
import qs.Ui as Ui

FocusScope {
  id: root
  readonly property var style: Commons.Style
  readonly property var popupPalette: Commons.Color.popups
  readonly property color ink: popupPalette.text
  readonly property color muted: Qt.rgba(ink.r, ink.g, ink.b, 0.72)
  readonly property color accent: Commons.Color.accent
  property string currentPeriod: ""
  property bool popupOpen: false
  property bool reviewTab: false
  property bool schedulerEnabled: false
  property bool statusLoaded: false
  property bool toggleBusy: false
  property bool settingsLoaded: false
  property bool settingsBusy: false
  property bool reviewBusy: false
  property bool scanning: false
  property bool reviewLoaded: false
  property string scheduleMessage: ""
  property string reviewMessage: ""
  property string nextSlot: ""
  property int lightCount: 0
  property int darkCount: 0
  property var reviewItems: []
  property int reviewIndex: 0
  property bool solar: false
  property string rotationPool: "scheduled"
  property bool manualBusy: false
  property string manualMessage: ""
  signal quickRequested(string method)
  readonly property var current: reviewItems[reviewIndex] || null
  implicitHeight: body.implicitHeight
  signal saveRequested(var values)
  signal rescanRequested()
  signal rotationRequested()
  signal decisionRequested(string slug, string stamp, string decision)
  signal closeRequested()

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }
  function t(key) { return strings.t(key) }

  function fill(values) {
    solar = values.mode === "solar"
    rotationPool = values.rotationPool || "scheduled"
    day.text = values.dayStart
    night.text = values.nightStart
    interval.text = String(values.intervalMinutes)
    latitude.text = values.latitude === undefined ? "" : String(values.latitude)
    longitude.text = values.longitude === undefined ? "" : String(values.longitude)
  }

  function save() {
    if (root.settingsBusy || !root.settingsLoaded) return
    var time = /^(?:[01]\d|2[0-3]):[0-5]\d$/
    var dawn = day.text.trim(), dusk = night.text.trim(), every = interval.text.trim()
    if (!time.test(dawn) || !time.test(dusk) || dawn === dusk) {
      root.scheduleMessage = t("invalidTime")
      return
    }
    if (!/^\d+$/.test(every) || Number(every) < 5 || Number(every) > 720) {
      root.scheduleMessage = t("invalidInterval")
      return
    }
    var coord = /^[-+]?(?:\d+(?:\.\d+)?|\.\d+)$/
    var lat = latitude.text.trim(), lon = longitude.text.trim()
    if (root.solar && (!coord.test(lat) || !coord.test(lon) || Math.abs(Number(lat)) > 90 || Math.abs(Number(lon)) > 180)) {
      root.scheduleMessage = t("invalidCoordinates")
      return
    }
    var values = { mode: root.solar ? "solar" : "fixed", dayStart: dawn, nightStart: dusk, intervalMinutes: Number(every), rotationPool: root.rotationPool }
    if (coord.test(lat) && Math.abs(Number(lat)) <= 90) values.latitude = Number(lat)
    if (coord.test(lon) && Math.abs(Number(lon)) <= 180) values.longitude = Number(lon)
    root.saveRequested(values)
  }

  function decide(value) {
    if (!root.reviewBusy && root.current) root.decisionRequested(root.current.slug, root.current.stamp, value)
  }

  Keys.onEscapePressed: root.closeRequested()

  component Label: Text {
    textFormat: Text.PlainText
    color: root.ink
    font.family: root.style.font.family
    font.pixelSize: root.style.font.body
    wrapMode: Text.Wrap
  }
  component Muted: Label { color: root.muted; font.pixelSize: root.style.font.bodySmall }
  component Action: Ui.Button { foreground: root.ink; accent: root.accent; focusable: true }
  component Field: Ui.TextField { foreground: root.ink; accent: root.accent; selectByMouse: true }

  Flickable {
    anchors.fill: parent
    contentWidth: width
    contentHeight: body.implicitHeight
    boundsBehavior: Flickable.StopAtBounds
    interactive: contentHeight > height
    clip: true

    ColumnLayout {
      id: body
      width: parent.width
      spacing: root.style.space(12)

      RowLayout {
        Layout.fillWidth: true
        spacing: root.style.space(8)
        SchedulerMark {
          Layout.preferredWidth: root.style.space(40)
          Layout.preferredHeight: root.style.space(40)
          ink: root.ink
          period: root.currentPeriod
          engaged: root.popupOpen
          motionDuration: root.style.duration(1300)
        }
        ColumnLayout {
          Layout.fillWidth: true
          spacing: root.style.space(3)
          Label {
            Layout.fillWidth: true
            text: root.t("title")
            font.pixelSize: root.style.font.subtitle
            font.bold: true
          }
          Muted {
            Layout.fillWidth: true
            text: !root.statusLoaded ? root.t("checking") : root.schedulerEnabled ? root.t("running") : root.t("paused")
          }
        }
        Action {
          text: root.schedulerEnabled ? root.t("pause") : root.t("resume")
          enabled: root.statusLoaded && !root.toggleBusy
          bordered: true
          onClicked: root.rotationRequested()
        }
        Action { iconText: "\u{F0156}"; tooltipText: root.t("close"); onClicked: root.closeRequested() }
      }

      Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: root.ink; opacity: 0.14 }

      RowLayout {
        spacing: root.style.space(6)
        Layout.fillWidth: true
        Action {
          Layout.fillWidth: true
          text: root.t("schedule")
          selected: !root.reviewTab
          onClicked: root.reviewTab = false
        }
        Action {
          Layout.fillWidth: true
          text: root.t("review") + (root.reviewLoaded && root.reviewItems.length ? " · " + root.reviewItems.length : "")
          selected: root.reviewTab
          onClicked: root.reviewTab = true
        }
      }

      ColumnLayout {
        visible: !root.reviewTab
        Layout.fillWidth: true
        spacing: root.style.space(10)
        RowLayout {
          Layout.fillWidth: true
          enabled: root.settingsLoaded && !root.settingsBusy
          Action { Layout.fillWidth: true; text: root.t("fixed"); bordered: true; selected: !root.solar; onClicked: root.solar = false }
          Action { Layout.fillWidth: true; text: root.t("solar"); bordered: true; selected: root.solar; onClicked: root.solar = true }
        }
        RowLayout {
          Layout.fillWidth: true
          enabled: root.statusLoaded && !root.manualBusy
          Action { Layout.fillWidth: true; text: root.t("nextWallpaper"); bordered: true; onClicked: root.quickRequested("nextWallpaper") }
          Action { Layout.fillWidth: true; text: root.t("nextTheme"); bordered: true; onClicked: root.quickRequested("nextTheme") }
        }
        Muted { Layout.fillWidth: true; visible: !!root.manualMessage; text: root.manualMessage ? root.t(root.manualMessage) : "" }
        Muted { text: root.t("rotationPool") }
        RowLayout {
          Layout.fillWidth: true
          enabled: root.settingsLoaded && !root.settingsBusy
          Action { Layout.fillWidth: true; text: root.t("poolScheduled"); bordered: true; selected: root.rotationPool === "scheduled"; onClicked: root.rotationPool = "scheduled" }
          Action { Layout.fillWidth: true; text: root.t("poolLight"); bordered: true; selected: root.rotationPool === "light"; onClicked: root.rotationPool = "light" }
          Action { Layout.fillWidth: true; text: root.t("poolDark"); bordered: true; selected: root.rotationPool === "dark"; onClicked: root.rotationPool = "dark" }
        }
        GridLayout {
          Layout.fillWidth: true
          columns: 2
          columnSpacing: root.style.space(12)
          rowSpacing: root.style.space(5)
          enabled: root.settingsLoaded && !root.settingsBusy
          Muted { text: root.t(root.solar ? "fallbackDay" : "dayStart"); Layout.fillWidth: true }
          Muted { text: root.t(root.solar ? "fallbackNight" : "nightStart"); Layout.fillWidth: true }
          Field { id: day; Layout.fillWidth: true; Accessible.name: root.t("dayStart"); placeholderText: "08:00"; maximumLength: 5 }
          Field { id: night; Layout.fillWidth: true; Accessible.name: root.t("nightStart"); placeholderText: "18:00"; maximumLength: 5 }
          Muted { text: root.t("interval"); Layout.columnSpan: 2; Layout.fillWidth: true }
          Field { id: interval; Layout.columnSpan: 2; Layout.fillWidth: true; Accessible.name: root.t("interval"); placeholderText: "30"; maximumLength: 3; inputMethodHints: Qt.ImhDigitsOnly }
          Muted { visible: root.solar; text: root.t("latitude"); Layout.fillWidth: true }
          Muted { visible: root.solar; text: root.t("longitude"); Layout.fillWidth: true }
          Field { id: latitude; visible: root.solar; Layout.fillWidth: true; Accessible.name: root.t("latitude"); maximumLength: 14; inputMethodHints: Qt.ImhFormattedNumbersOnly }
          Field { id: longitude; visible: root.solar; Layout.fillWidth: true; Accessible.name: root.t("longitude"); maximumLength: 14; inputMethodHints: Qt.ImhFormattedNumbersOnly }
        }
        Muted { Layout.fillWidth: true; text: root.t(root.solar ? "localOnly" : "clockHelp") }
        Muted { Layout.fillWidth: true; visible: root.scheduleMessage !== ""; text: root.scheduleMessage }
        RowLayout {
          Layout.fillWidth: true
          Muted { Layout.fillWidth: true; text: root.nextSlot ? root.t("next").arg(root.nextSlot) : "" }
          Action {
            selected: true
            text: root.t(root.settingsBusy ? "saving" : "save")
            enabled: root.settingsLoaded && !root.settingsBusy
            onClicked: root.save()
          }
        }
      }

      ColumnLayout {
        visible: root.reviewTab
        Layout.fillWidth: true
        spacing: root.style.space(10)
        RowLayout {
          Layout.fillWidth: true
          Muted {
            Layout.fillWidth: true
            text: root.scanning ? root.t("scanning") : root.reviewLoaded
              ? root.t("reviewTally").arg(root.lightCount).arg(root.darkCount).arg(root.reviewItems.length) : ""
          }
          Action { text: root.t("scan"); bordered: true; enabled: !root.reviewBusy; onClicked: root.rescanRequested() }
        }
        Label {
          visible: !!root.current || root.reviewLoaded
          Layout.fillWidth: true
          text: root.current ? root.current.slug : root.t("ready")
          font.pixelSize: root.style.font.subtitle
          font.bold: true
        }
        Muted {
          visible: !!root.current || root.reviewLoaded
          Layout.fillWidth: true
          text: !root.current ? root.t("readyHelp")
            : root.t(root.current.hint === "light" ? "suggestLight" : root.current.hint === "dark" ? "suggestDark" : "suggestUnknown")
              + "  ·  " + root.t("position").arg(root.reviewIndex + 1).arg(root.reviewItems.length)
        }
        Muted { visible: !!root.current; Layout.fillWidth: true; text: root.t("reviewHelp") }
        RowLayout {
          visible: !!root.current
          enabled: !root.reviewBusy
          Layout.fillWidth: true
          Action { Layout.fillWidth: true; text: root.t("useLight"); selected: root.current && root.current.hint === "light"; bordered: true; onClicked: root.decide("light") }
          Action { Layout.fillWidth: true; text: root.t("useDark"); selected: root.current && root.current.hint === "dark"; bordered: true; onClicked: root.decide("dark") }
        }
        RowLayout {
          visible: !!root.current
          enabled: !root.reviewBusy
          Layout.fillWidth: true
          Action { Layout.fillWidth: true; text: root.t("ignore"); onClicked: root.decide("ignore") }
          Action { Layout.fillWidth: true; text: root.t("later"); enabled: root.reviewItems.length > 1; onClicked: root.reviewIndex = (root.reviewIndex + 1) % root.reviewItems.length }
        }
        Muted { Layout.fillWidth: true; visible: root.reviewMessage !== ""; text: root.reviewMessage }
      }
    }
  }
}
