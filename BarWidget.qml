import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "io.github.cybermails.theme-scheduler"
  readonly property var barStyle: Style.bar
  property bool schedulerEnabled: false
  property bool statusLoaded: false
  property bool opened: false
  property var schedulerStatus: ({})
  property int refreshAttempts: 0
  readonly property string helper: decodeURIComponent(Qt.resolvedUrl("theme_discovery.py").toString().replace(/^file:\/\//, ""))
  readonly property bool busy: operation.running || processing
  property bool processing: false

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  CurrentTheme {
    id: appliedTheme
    path: Quickshell.env("HOME") + "/.local/state/omarchy/current/theme.name"
  }

  function ipc(method, args) { return ["omarchy-shell", root.moduleName, method].concat(args || []) }
  function refreshStatus() {
    if (statusProcess.running) return
    statusProcess.command = ipc("status")
    statusProcess.running = true
  }
  function toggleScheduler() {
    if (!root.statusLoaded || toggleProcess.running || settleTimer.running) return
    toggleProcess.command = ipc("setEnabled", [root.schedulerEnabled ? "false" : "true"])
    toggleProcess.running = true
  }
  function open() { showTab(false) }
  function close() { root.opened = false }
  function showTab(review) {
    if (root.opened && pane.reviewTab === review) { close(); return }
    if (!root.opened) {
      pane.reviewLoaded = false
      pane.reviewItems = []
      pane.reviewMessage = ""
      pane.settingsLoaded = false
      pane.scheduleMessage = ""
    }
    root.opened = true
    pane.reviewTab = review
    root.refreshStatus()
    root.loadTab()
  }
  function loadTab() {
    if (!root.opened || root.busy) return
    if (pane.reviewTab && !pane.reviewLoaded) run("popup-review")
    else if (!pane.reviewTab && !pane.settingsLoaded) run("popup-settings")
  }
  function run(kind, args, body, manualRescan) {
    if (root.busy) return
    operation.kind = kind
    operation.body = body || ""
    operation.manualRescan = manualRescan === true
    operation.stdinEnabled = kind === "popup-save"
    operation.command = ["/usr/bin/python3", "-B", root.helper, kind].concat(args || [])
    operation.running = true
  }
  function handleOperation(kind, exitCode, text, manualRescan) {
    var data = {}
    try { data = JSON.parse(text) } catch (error) {}
    root.processing = false
    if (!root.opened) return
    if (kind === "popup-settings") {
      if (exitCode === 0 && data.settings) {
        pane.solarTimes = data.solarTimes || null
        pane.cityOptions = data.cityOptions || []
        pane.fill(data.settings)
        pane.scheduleMessage = data.warning || ""
        pane.settingsLoaded = true
      } else pane.scheduleMessage = pane.t("loadFailed")
    } else if (kind === "popup-save") {
      if (exitCode === 0 && data.ok) {
        if (data.settings) pane.fill(data.settings)
        pane.solarTimes = data.solarTimes || null
        reloadProcess.completion = pane.solar && pane.rotationPool === "scheduled" && !pane.solarTimes
            ? pane.t("saved") : (data.warning || pane.t("saved"))
        reloadProcess.command = ipc("reload")
        reloadProcess.running = true
      } else pane.scheduleMessage = data.error || pane.t("saveFailed")
    } else if (kind === "popup-solar-preview") {
      pane.solarTimes = exitCode === 0 ? (data.solarTimes || null) : null
      if (exitCode !== 0) pane.scheduleMessage = pane.t("solarPreviewFailed")
    } else if (kind === "popup-review") {
      if (exitCode === 0 && Array.isArray(data.items)) {
        pane.reviewItems = data.items
        pane.reviewIndex = 0
        pane.lightCount = data.lightCount
        pane.darkCount = data.darkCount
        pane.reviewLoaded = true
        if (data.blockedCount > 0) pane.reviewMessage = pane.t("scanBlocked").arg(data.blockedCount)
        else if (manualRescan) pane.reviewMessage = pane.t("scanComplete")
      } else pane.reviewMessage = pane.t("scanFailed")
    } else if (kind === "popup-decide") {
      if (exitCode === 0 && data.ok) {
        pane.reviewMessage = pane.t("decisionSaved")
        pane.reviewLoaded = false
        pane.reviewItems = []
        reloadProcess.completion = ""
        reloadProcess.command = ipc("reload")
        reloadProcess.running = true
      } else pane.reviewMessage = pane.t("decisionFailed")
    }
    // A tab change while a request was running must still load the other tab.
    if (((kind === "popup-settings" || kind === "popup-solar-preview") && pane.reviewTab) || (kind === "popup-review" && !pane.reviewTab) ||
        (kind === "popup-decide" && exitCode === 0)) Qt.callLater(root.loadTab)
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    labelVisible: false
    hasVisualContent: true
    fixedWidth: vertical ? barSize : root.barStyle.iconSlot
    fixedHeight: vertical ? root.barStyle.iconSlot : barSize
    active: root.opened || (root.statusLoaded && !root.schedulerEnabled)
    tooltipText: pane.t("title")
    SchedulerTrayMark {
      anchors.centerIn: parent
      width: Math.min(button.width, button.height, Math.round(root.barStyle.iconCanvas * 1.5))
      height: width
      scale: button.pressScale
      ink: root.statusLoaded && !root.schedulerEnabled ? button.activeColor : button.foreground
      period: root.schedulerStatus.iconPeriod || ""
    }
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.LeftButton) root.showTab(false)
      else if (mouseButton === Qt.RightButton) root.showTab(true)
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: root
    bar: root.bar
    owner: root
    open: root.opened
    focusTarget: pane
    contentWidth: fittedContentWidth(Style.space(400))
    contentHeight: fittedContentHeight(pane.implicitHeight)

    SchedulerPane {
      id: pane
      anchors.fill: parent
      headerBleed: panel.padding
      headerRadius: Math.max(0, Style.cornerRadius - Math.max(Border.top(panel.borderSpec), Border.left(panel.borderSpec), Border.right(panel.borderSpec)))
      popupOpen: root.opened
      currentPeriod: root.schedulerStatus.iconPeriod || ""
      currentThemeName: appliedTheme.displayName
      statusLoaded: root.statusLoaded
      schedulerEnabled: root.schedulerEnabled
      toggleBusy: toggleProcess.running || settleTimer.running
      settingsBusy: root.busy || reloadProcess.running || manualBusy
      solarPreviewBusy: root.busy && operation.kind === "popup-solar-preview"
      reviewBusy: root.busy
      scanning: root.busy && operation.kind === "popup-review"
      pendingReviewCount: root.schedulerStatus.discoveryReady ? (root.schedulerStatus.themeCounts?.pending ?? 0) : 0
      nextSlot: root.schedulerStatus.nextChange === "none scheduled" ? "" : (root.schedulerStatus.nextChange || "")
      onReviewTabChanged: root.loadTab()
      onCloseRequested: root.close()
      manualBusy: quickProcess.running || root.schedulerStatus.manualResult === "working"
      manualMessage: quickProcess.running ? "working" : (quickProcess.feedback || root.schedulerStatus.manualResult || "")
      onPoolRequested: function(pool) {
        if (quickProcess.running || root.busy || reloadProcess.running) return
        quickProcess.feedback = ""
        quickProcess.command = root.ipc("setPool", [pool])
        quickProcess.running = true
      }
      onQuickRequested: function(method) {
        if (quickProcess.running) return
        quickProcess.feedback = ""
        quickProcess.command = root.ipc(method)
        quickProcess.running = true
      }
      onRotationRequested: root.toggleScheduler()
      onSolarCityRequested: function(city) {
        pane.scheduleMessage = ""
        root.run("popup-solar-preview", [city])
      }
      onSaveRequested: function(values) {
        pane.scheduleMessage = ""
        root.run("popup-save", [], JSON.stringify(values) + "\n")
      }
      onRescanRequested: {
        pane.reviewMessage = ""
        root.run("popup-review", [], "", true)
        if (!reloadProcess.running) {
          reloadProcess.completion = ""
          reloadProcess.command = root.ipc("reload")
          reloadProcess.running = true
        }
      }
      onDecisionRequested: function(slug, stamp, decision) {
        pane.reviewMessage = ""
        root.run("popup-decide", [slug, stamp, decision])
      }
    }
  }

  Process {
    id: operation
    property string kind: ""
    property string body: ""
    property bool manualRescan: false
    stdout: StdioCollector { id: response; waitForEnd: true }
    onStarted: if (kind === "popup-save") { operation.write(body); body = "" }
    onExited: function(code) {
      root.processing = true
      var request = kind
      var output = response.text
      var wasManual = manualRescan
      Qt.callLater(function() { root.handleOperation(request, code, output, wasManual) })
    }
  }

  Process {
    id: reloadProcess
    property string completion: ""
    stdout: StdioCollector { id: reloadResponse; waitForEnd: true }
    onExited: function(code) {
      if (completion) pane.scheduleMessage = code === 0 && reloadResponse.text.trim() === "reloaded"
          ? completion : pane.t("savedReloadFailed")
      settleTimer.restart()
    }
  }

  Process {
    id: statusProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          const status = JSON.parse(text)
          root.schedulerStatus = status
          if (pane.settingsLoaded && status.rotationPool) pane.rotationPool = status.rotationPool
          root.schedulerEnabled = status.enabled === true
          root.statusLoaded = true
          if (!status.settingsSaved && root.refreshAttempts > 0) {
            root.refreshAttempts--
            settleTimer.restart()
          }
        } catch (error) {
          root.statusLoaded = false
        }
      }
    }
  }

  Timer {
    interval: 400
    repeat: true
    running: root.opened && root.schedulerStatus.manualResult === "working"
    onTriggered: root.refreshStatus()
  }
  Process {
    id: quickProcess
    property string feedback: ""
    stdout: StdioCollector { id: quickResponse; waitForEnd: true }
    onExited: function(code) {
      feedback = code === 0 && quickResponse.text.trim() === "working" ? "" : "tryAgain"
      root.refreshStatus()
      settleTimer.restart()
    }
  }
  Process {
    id: toggleProcess
    onExited: function() {
      root.refreshAttempts = 3
      settleTimer.restart()
    }
  }
  Timer { id: settleTimer; interval: 250; onTriggered: root.refreshStatus() }
  // Keep the stationary tray scene current even when the popup is closed.
  Timer { interval: root.opened ? 15000 : 30000; running: true; repeat: true; onTriggered: root.refreshStatus() }
  Component.onCompleted: Qt.callLater(root.refreshStatus)
}
