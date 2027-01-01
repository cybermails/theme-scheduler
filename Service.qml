import QtQuick
import Quickshell
import Quickshell.Io
import "ScheduleModel.js" as ScheduleModel

Item {
  id: root

  // Injected by omarchy-shell (the service loader).
  property var shell: null
  property var manifest: null

  property var schedulePlan: null
  // The theme last applied by this plugin this session (so we don't re-apply
  // the same theme on every tick).
  property string lastAppliedTheme: ""
  property string manualResult: ""
  // "period:boundary:slotIndex" of the last handled automatic slot.
  property string lastSlotKey: ""
  property bool timerEnabled: false
  property bool enabledStateLoaded: false
  property bool discoveryReady: false
  property var discovered: ({ light: [], dark: [], pending: [] })
  property var prompted: []
  property bool manualScan: false
  property bool reviewing: false
  property bool desiredEnabled: false
  property bool settingsSaved: true

  // schedule.json lives next to the plugin manifest. manifest.__sourceDir is
  // stamped by the host on the public manifest passed to plugins.
  readonly property string sourceDirectory: manifest && manifest.__sourceDir ? manifest.__sourceDir : ""
  function discoveryCommand(action) {
    return ["/usr/bin/python3", "-B", root.sourceDirectory + "/theme_discovery.py", action]
  }

  function scanThemes() {
    if (!root.sourceDirectory || scanProcess.running) return
    scanProcess.command = root.discoveryCommand("scan")
    scanProcess.running = true
  }

  function showScanNotice(title, body) {
    Quickshell.execDetached(["notify-send", "--app-name=Theme Cycler",
                             "Theme Cycler: " + title, body])
  }

  function finishManualScan(result) {
    if (!root.manualScan) return
    root.manualScan = false
    if (!result) {
      root.showScanNotice("scan failed", "Could not check installed themes. The existing rotation is unchanged.")
      return
    }
    if (result.pending.length) return // The review notification is the confirmation.
    var lines = ["No themes need review."]
    for (var i = 0; i < 2; i++) {
      var group = i === 0 ? result.light : result.dark
      if (!group.length) continue
      var names = group.slice(0, 4).join(", ")
      if (group.length > 4) names += " and " + (group.length - 4) + " more"
      lines.push((i === 0 ? "Light" : "Dark") + " themes in rotation: " + names)
    }
    root.showScanNotice("scan complete", lines.join("\n"))
  }

  function promptNextTheme() {
    if (!root.reviewing || reviewProcess.running) return
    if (root.prompted.length >= 5) {
      root.reviewing = false
      if (root.discovered.pending.length)
        root.showScanNotice("review paused", "Right-click again to continue reviewing themes.")
      return
    }
    var slug = root.discovered.pending.find(function(name) { return root.prompted.indexOf(name) === -1 })
    if (!slug) { root.reviewing = false; return }
    root.prompted = root.prompted.concat([slug])
    reviewProcess.command = root.discoveryCommand("review").concat([slug])
    reviewProcess.running = true
  }

  function loadSchedule() {
    if (catProcess.running) return
    if (!root.sourceDirectory) {
      console.warn("ThemeScheduler: no plugin source dir; cannot read schedule")
      root.schedulePlan = null
      return
    }
    catProcess.command = root.discoveryCommand("get-schedule")
    catProcess.running = true
  }

  function loadEnabledState() {
    if (!root.sourceDirectory) return
    enabledProcess.command = root.discoveryCommand("get-enabled")
    enabledProcess.running = true
  }

  function persistEnabledState(value) {
    if (!root.sourceDirectory) return
    persistProcess.command = root.discoveryCommand("set-enabled").concat([value ? "true" : "false"])
    persistProcess.running = true
  }

  // Check every 30 seconds while enabled, but only act on a new slot.
  // Refresh local solar boundaries once per day; do not rescan theme folders.
  function applyDue() {
    if (!root.enabledStateLoaded || !root.timerEnabled || !root.discoveryReady || applyProcess.running) return
    if (!root.schedulePlan || root.schedulePlan.date !== ScheduleModel.todayKey()) {
      root.loadSchedule()
      return
    }
    var now = ScheduleModel.nowMinute()
    var schedule = root.schedulePlan

    var theme = ScheduleModel.themeForSlot(schedule, now, root.discovered)
    if (!theme) return

    var slot = ScheduleModel.slot(schedule, now)
    var slotKey = slot.period + ":" + slot.boundary + ":" + slot.index

    // Refreshing the pool must not switch the desktop in the middle of a slot.
    if (slotKey === root.lastSlotKey) return

    root.lastSlotKey = slotKey
    applyProcess.manualAction = ""
    applyProcess.requestedTheme = theme
    applyProcess.command = root.discoveryCommand("apply").concat([theme, ScheduleModel.poolForPeriod(schedule, slot.period)])
    applyProcess.running = true
  }

  function manual(action, pool) {
    if (applyProcess.running || !root.enabledStateLoaded || (action === "set-pool" && catProcess.running)) return "busy"
    let args = []
    applyProcess.manualSlotKey = ""
    if (action === "next-theme" || action === "set-pool") {
      const plan = root.schedulePlan
      const current = ScheduleModel.slot(plan, ScheduleModel.nowMinute())
      if (!current) return "busy"
      args = [action === "set-pool" ? pool : ScheduleModel.poolForPeriod(plan, current.period)]
      if (action === "set-pool" && pool === "scheduled") args.push(current.period === "day" ? "light" : "dark")
      if (root.timerEnabled) applyProcess.manualSlotKey = current.period + ":" + current.boundary + ":" + current.index
    }
    root.manualResult = "working"
    applyProcess.requestedTheme = ""
    applyProcess.manualAction = action
    applyProcess.command = root.discoveryCommand(action).concat(args)
    applyProcess.running = true
    return "working"
  }

  // Catch up on startup instead of waiting for the next scheduled slot.
  function applyMissed() {
    if (root.lastAppliedTheme === "") root.applyDue()
  }

  Timer {
    id: tickTimer
    interval: 30000
    running: false
    repeat: true
    onTriggered: root.applyDue()
  }

  Process {
    id: catProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var plan = JSON.parse(text)
          if (!plan || !Array.isArray(plan.boundaries)) throw new Error("unexpected schedule output")
          root.schedulePlan = plan
          if (plan.warning) console.warn("ThemeScheduler:", plan.warning)
          root.applyDue()
        } catch (error) {
          root.schedulePlan = null
          console.warn("ThemeScheduler: invalid schedule output")
        }
      }
    }
    onExited: function(exitCode) {
      if (exitCode !== 0) {
        console.warn("ThemeScheduler: failed to read schedule (exit", exitCode, ")")
        root.schedulePlan = null
      }
    }
  }

  Process {
    id: enabledProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        root.timerEnabled = String(text).trim() === "true"
        root.enabledStateLoaded = true
        tickTimer.running = root.timerEnabled
        if (root.timerEnabled) root.applyMissed()
        console.log("ThemeScheduler: persisted state", root.timerEnabled ? "enabled" : "paused")
      }
    }
  }

  Process {
    id: persistProcess
    onExited: function(exitCode) {
      root.settingsSaved = exitCode === 0
      if (exitCode !== 0) {
        root.showScanNotice("rotation setting not saved", "Rotation is paused in this session. Check settings before restarting the shell.")
        return
      }
      if (root.desiredEnabled) {
        root.timerEnabled = true
        tickTimer.running = true
        root.lastAppliedTheme = ""
        root.lastSlotKey = ""
        root.applyMissed()
      }
    }
  }

  Process {
    id: applyProcess
    property string manualAction: ""
    property string manualSlotKey: ""
    property string requestedTheme: ""
    onExited: function(exitCode) {
      if (manualAction) {
        if ((exitCode === 0 || (manualAction === "set-pool" && exitCode === 4)) && manualSlotKey && root.timerEnabled) root.lastSlotKey = manualSlotKey
        root.manualResult = exitCode === 0 ? (manualAction === "next-wallpaper" ? "wallpaperDone" : manualAction === "set-pool" ? "poolSaved" : "themeDone")
                          : manualAction !== "next-wallpaper" && exitCode === 3 ? "emptyPool"
                          : manualAction === "set-pool" && exitCode === 4 ? "poolAlreadyMatches"
                          : manualAction === "next-theme" && exitCode === 4 ? "singleTheme" : "manualFailed"
        if (manualAction === "set-pool") root.loadSchedule()
        manualAction = ""
        return
      }
      if (exitCode === 0) root.lastAppliedTheme = requestedTheme
      else console.warn("ThemeScheduler: theme application skipped or failed")
    }
  }

  // Discover themes on startup or on request, not on the rotation timer.
  Process {
    id: scanProcess
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var result = JSON.parse(text)
          if (!Array.isArray(result.light) || !Array.isArray(result.dark) || !Array.isArray(result.pending))
            throw new Error("unexpected discovery result")
          root.discovered = result
          root.finishManualScan(result)
          root.promptNextTheme()
        } catch (error) {
          if (String(text).trim()) console.warn("ThemeScheduler: invalid discovery output", error)
          root.finishManualScan(null)
        }
      }
    }
    onExited: function(exitCode) {
      if (exitCode !== 0) {
        console.warn("ThemeScheduler: theme discovery failed (exit", exitCode, ")")
        root.finishManualScan(null)
      }
      root.discoveryReady = true
      root.applyMissed()
    }
  }

  Process {
    id: reviewProcess
    onExited: function(exitCode) {
      if (exitCode !== 0) console.warn("ThemeScheduler: theme review failed (exit", exitCode, ")")
      Qt.callLater(root.scanThemes)
    }
  }

  Component.onCompleted: Qt.callLater(function() {
    root.loadSchedule()
    root.loadEnabledState()
    root.scanThemes()
  })

  IpcHandler {
    target: "io.github.cybermails.theme-scheduler"

    function nextWallpaper(): string { return root.manual("next-wallpaper") }
    function nextTheme(): string { return root.manual("next-theme") }
    function setPool(pool: string): string {
      if (pool !== "scheduled" && pool !== "light" && pool !== "dark") return "invalid"
      return root.manual("set-pool", pool)
    }

    function status(): string {
      var now = ScheduleModel.nowMinute()
      var schedule = root.schedulePlan
      // A paused rotation still needs fresh solar boundaries for the tray.
      if (schedule && schedule.date !== ScheduleModel.todayKey()) root.loadSchedule()
      var nextChange = ScheduleModel.nextSlotChange(schedule, now)
      var currentTheme = ScheduleModel.themeForSlot(schedule, now, root.discovered)
      var currentPeriod = ScheduleModel.activePeriod(schedule, now)
      return JSON.stringify({
        enabled: root.timerEnabled,
        running: tickTimer.running,
        schedule: schedule ? schedule.boundaries.filter(function(e) { return !e.dayOffset }) : [],
        intervalMinutes: schedule ? schedule.intervalMinutes : null,
        manualResult: catProcess.running && root.manualResult !== "" ? "working" : root.manualResult,
        rotationPool: schedule ? schedule.rotationPool || "scheduled" : "scheduled",
        scheduleMode: schedule ? schedule.mode : "",
        scheduleWarning: schedule ? schedule.warning : "",
        lastAppliedTheme: root.lastAppliedTheme,
        lastSlotKey: root.lastSlotKey,
        currentTheme: currentTheme,
        currentPeriod: currentPeriod,
        iconPeriod: schedule ? ScheduleModel.iconPeriod(schedule, now) : "",
        discoveryReady: root.discoveryReady,
        themeCounts: {light: root.discovered.light.length, dark: root.discovered.dark.length,
                      pending: root.discovered.pending.length},
        settingsSaved: root.settingsSaved,
        nextChange: nextChange || "none scheduled"
      })
    }

    function reload(): string {
      root.loadSchedule()
      root.scanThemes()
      return "reloaded"
    }

    function reviewThemes(): string {
      if (reviewProcess.running) {
        root.showScanNotice("review already open", "Use the earlier notification to choose Light, Dark, or Ignore.")
        return "review already open"
      }
      root.prompted = []
      root.manualScan = true
      root.reviewing = true
      root.scanThemes()
      return "checking for themes to review"
    }

    function setEnabled(value: string): string {
      if (!root.enabledStateLoaded || persistProcess.running) return "busy"
      if (value !== "true" && value !== "false") return "invalid"
      root.desiredEnabled = value === "true"
      root.settingsSaved = false
      if (!root.desiredEnabled) {
        root.timerEnabled = false
        tickTimer.running = false
      }
      root.persistEnabledState(root.desiredEnabled)
      return root.desiredEnabled ? "enabling" : "paused; saving"
    }
  }
}
