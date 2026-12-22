import QtQuick
import Quickshell.Io

// Read Omarchy's applied theme, not the scheduler's planned theme.
FileView {
  id: root
  watchChanges: true
  printErrors: false
  property string displayName: ""

  onFileChanged: reload()
  onLoadFailed: displayName = ""
  onLoaded: {
    const name = text().trim()
    if (!name || name.length > 128 || /[\u0000-\u001f\u007f]/.test(name)) {
      displayName = ""
      return
    }
    displayName = /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(name)
        ? name.split("-").map(part => part.charAt(0).toUpperCase() + part.slice(1)).join(" ")
        : name
  }
}
