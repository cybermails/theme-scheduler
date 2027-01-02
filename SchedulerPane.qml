pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import qs.Commons as Commons
import qs.Ui as Ui
import "ClockFormat.js" as Clock

FocusScope {
  id: root
  readonly property var style: Commons.Style
  readonly property var popupPalette: Commons.Color.popups
  readonly property color ink: popupPalette.text
  readonly property color muted: Qt.rgba(ink.r, ink.g, ink.b, 0.72)
  readonly property color accent: Commons.Color.accent
  property string currentPeriod: ""
  property string currentThemeName: ""
  property real headerBleed: 0
  property real headerRadius: 0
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
  property int pendingReviewCount: 0
  readonly property int shownReviewCount: reviewLoaded ? reviewItems.length : pendingReviewCount
  property string scheduleMessage: ""
  property string reviewMessage: ""
  property string nextSlot: ""
  property int lightCount: 0
  property int darkCount: 0
  property var reviewItems: []
  property int reviewIndex: 0
  property bool solar: false
  property var solarTimes: null
  property var cityOptions: []
  property string solarCity: ""
  property string savedSolarCity: ""
  property bool solarPreviewBusy: false
  signal solarCityRequested(string city)
  onSolarCityChanged: cityPicker.value = solarCity
  property string rotationPool: "scheduled"
  property string savedDay: "08:00"
  property string savedNight: "18:00"
  property bool savedSolar: false
  property bool manualBusy: false
  property string manualMessage: ""
  signal quickRequested(string method)
  signal poolRequested(string pool)
  readonly property var current: reviewItems[reviewIndex] || null
  implicitHeight: header.height + body.implicitHeight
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
    day.text = Clock.toDisplay(values.dayStart)
    night.text = Clock.toDisplay(values.nightStart)
    savedDay = values.dayStart
    savedNight = values.nightStart
    savedSolar = solar
    solarCity = values.solarCity || ""
    savedSolarCity = solarCity
    interval.text = String(values.intervalMinutes)
  }

  function save() {
    if (root.settingsBusy || !root.settingsLoaded) return
    var dawn = Clock.toCanonical(day.text), dusk = Clock.toCanonical(night.text), every = interval.text.trim()
    if (root.rotationPool !== "scheduled") { dawn = root.savedDay; dusk = root.savedNight }
    if (!dawn || !dusk || dawn === dusk) {
      root.scheduleMessage = t("invalidTime")
      return
    }
    if (!/^\d+$/.test(every) || Number(every) < 5 || Number(every) > 720) {
      root.scheduleMessage = t("invalidInterval")
      return
    }
    var values = { mode: (root.rotationPool === "scheduled" ? root.solar : root.savedSolar) ? "solar" : "fixed", dayStart: dawn, nightStart: dusk, intervalMinutes: Number(every), rotationPool: root.rotationPool }
    values.solarCity = root.rotationPool === "scheduled" && root.solar ? root.solarCity : root.savedSolarCity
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

  Item {
    id: header
    objectName: "schedulerHeader"
    anchors.top: parent.top
    width: parent.width
    height: Math.max(root.style.space(88), headerControls.implicitHeight + root.style.space(12))

    SchedulerLandscape {
      objectName: "schedulerHeaderArt"
      anchors.fill: parent
      anchors.topMargin: -root.headerBleed
      anchors.leftMargin: -root.headerBleed
      anchors.rightMargin: -root.headerBleed
      cornerRadius: root.headerRadius
      dark: 0.2126 * root.ink.r + 0.7152 * root.ink.g + 0.0722 * root.ink.b > 0.55
    }

    RowLayout {
      id: headerControls
      anchors.fill: parent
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
        Muted {
          Layout.fillWidth: true
          text: root.t("currentTheme").arg(root.currentThemeName || root.t("unknownTheme"))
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
  }

  Flickable {
    objectName: "schedulerScroll"
    anchors.top: header.bottom
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.bottom: parent.bottom
    contentWidth: width
    contentHeight: body.implicitHeight
    boundsBehavior: Flickable.StopAtBounds
    interactive: contentHeight > height
    clip: true

    ColumnLayout {
      id: body
      width: parent.width
      spacing: root.style.space(12)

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
          objectName: "themeReviewButton"
          text: root.shownReviewCount > 0 ? root.t("reviewWithCount").arg(root.shownReviewCount) : root.t("review")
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
          visible: root.rotationPool === "scheduled"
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
          enabled: root.settingsLoaded && !root.settingsBusy && !root.manualBusy
          Action { Layout.fillWidth: true; text: root.t("poolScheduled"); bordered: true; selected: root.rotationPool === "scheduled"; onClicked: root.poolRequested("scheduled") }
          Action { Layout.fillWidth: true; text: root.t("poolLight"); bordered: true; selected: root.rotationPool === "light"; onClicked: root.poolRequested("light") }
          Action { Layout.fillWidth: true; text: root.t("poolDark"); bordered: true; selected: root.rotationPool === "dark"; onClicked: root.poolRequested("dark") }
        }
        Muted {
          visible: root.rotationPool === "scheduled" && root.solar
          text: root.t("solarLocation")
        }
        Ui.SearchableDropdown {
          id: cityPicker
          objectName: "solarCityPicker"
          Layout.fillWidth: true
          visible: root.rotationPool === "scheduled" && root.solar
          enabled: root.settingsLoaded && !root.settingsBusy
          showLabel: false
          options: [{value: "", label: root.t("systemTimeZone")}].concat(root.cityOptions)
          placeholderText: root.t("searchCities")
          Accessible.name: root.t("solarLocation")
          onChanged: function(city) {
            if (city === root.solarCity) return
            root.solarCity = city
            root.solarCityRequested(city)
          }
        }
        GridLayout {
          Layout.fillWidth: true
          columns: 2
          columnSpacing: root.style.space(12)
          rowSpacing: root.style.space(5)
          enabled: root.settingsLoaded && !root.settingsBusy
          Muted { visible: root.rotationPool === "scheduled"; text: root.t(root.solar ? "sunrise" : "dayStart"); Layout.fillWidth: true }
          Muted { visible: root.rotationPool === "scheduled"; text: root.t(root.solar ? "sunset" : "nightStart"); Layout.fillWidth: true }
          Field { id: day; objectName: "fixedDayField"; visible: root.rotationPool === "scheduled" && !root.solar; Layout.fillWidth: true; Accessible.name: root.t("dayStart"); placeholderText: "8:00 AM"; maximumLength: 16 }
          Field { id: night; objectName: "fixedNightField"; visible: root.rotationPool === "scheduled" && !root.solar; Layout.fillWidth: true; Accessible.name: root.t("nightStart"); placeholderText: "6:00 PM"; maximumLength: 16 }
          Field { objectName: "solarSunriseField"; visible: root.rotationPool === "scheduled" && root.solar; Layout.fillWidth: true; readOnly: true; Accessible.name: root.t("sunrise"); text: root.solarPreviewBusy ? "…" : root.solarTimes ? Clock.toDisplay(root.solarTimes.sunrise) : root.t("solarUnavailable") }
          Field { objectName: "solarSunsetField"; visible: root.rotationPool === "scheduled" && root.solar; Layout.fillWidth: true; readOnly: true; Accessible.name: root.t("sunset"); text: root.solarPreviewBusy ? "…" : root.solarTimes ? Clock.toDisplay(root.solarTimes.sunset) : root.t("solarUnavailable") }
          Muted { text: root.t("interval"); Layout.columnSpan: 2; Layout.fillWidth: true }
          Field { id: interval; Layout.columnSpan: 2; Layout.fillWidth: true; Accessible.name: root.t("interval"); placeholderText: "30"; maximumLength: 3; inputMethodHints: Qt.ImhDigitsOnly }
        }
        Muted { visible: root.rotationPool === "scheduled"; Layout.fillWidth: true; text: root.t(root.solar ? "localOnly" : "clockHelp") }
        Muted {
          visible: root.settingsLoaded && root.rotationPool === "scheduled" && root.solar && !root.solarPreviewBusy && !root.solarTimes
          Layout.fillWidth: true
          text: root.t("solarFallback").arg(Clock.toDisplay(root.savedDay)).arg(Clock.toDisplay(root.savedNight))
        }
        Muted { Layout.fillWidth: true; visible: root.scheduleMessage !== ""; text: root.scheduleMessage }
        RowLayout {
          Layout.fillWidth: true
          Muted { objectName: "nextSwitchClock"; Layout.fillWidth: true; text: Clock.toDisplay(root.nextSlot) ? root.t("next").arg(Clock.toDisplay(root.nextSlot)) : "" }
          Action {
            selected: true
            text: root.t(root.settingsBusy ? "saving" : root.rotationPool === "scheduled" ? "saveTiming" : "saveInterval")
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