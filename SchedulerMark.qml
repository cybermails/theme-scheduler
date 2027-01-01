pragma ComponentBehavior: Bound
import QtQuick

Canvas {
  id: root
  required property color ink
  property string period: ""
  property bool engaged: false
  property int motionDuration: 0
  property real rise: 1

  function startRise() {
    opening.stop()
    if (engaged && motionDuration > 0 && (period === "day" || period === "night")) {
      rise = 0
      opening.start()
    } else rise = 1
  }

  onEngagedChanged: startRise()
  onPeriodChanged: { startRise(); requestPaint() }
  onMotionDurationChanged: if (motionDuration <= 0) startRise()
  onRiseChanged: requestPaint()
  onInkChanged: requestPaint()
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()
  Component.onCompleted: { if (!opening.running && engaged) startRise(); requestPaint() }

  // Clean silhouettes based on the supplied artwork. The same ridge is
  // used to paint the mountains and clip the sky, with no opaque backdrop.
  function ridge(ctx) {
    ctx.lineTo(7, 75); ctx.lineTo(28, 53); ctx.lineTo(35, 57)
    ctx.lineTo(51, 39); ctx.lineTo(70, 57); ctx.lineTo(77, 51); ctx.lineTo(94, 75)
  }

  function landscape(ctx) {
    ctx.beginPath(); ctx.moveTo(7, 75); ridge(ctx)
    ctx.lineTo(77, 61); ctx.lineTo(62, 68); ctx.lineTo(68, 61)
    ctx.lineTo(54, 48); ctx.lineTo(50, 59); ctx.lineTo(45, 55)
    ctx.lineTo(30, 67); ctx.lineTo(33, 61); ctx.lineTo(28, 60)
    ctx.closePath(); ctx.fill()
    ctx.beginPath(); ctx.moveTo(55, 72)
    ctx.bezierCurveTo(22, 73, 18, 79, 44, 81)
    ctx.bezierCurveTo(66, 83, 56, 90, 38, 87)
    ctx.bezierCurveTo(28, 84, 19, 86, 13, 92)
    ctx.bezierCurveTo(31, 87, 36, 98, 58, 91)
    ctx.bezierCurveTo(74, 85, 78, 96, 89, 89)
    ctx.bezierCurveTo(75, 93, 80, 81, 55, 79)
    ctx.bezierCurveTo(29, 77, 44, 74, 55, 72)
    ctx.closePath(); ctx.fill()
    ctx.beginPath(); ctx.moveTo(18, 96)
    ctx.bezierCurveTo(33, 89, 39, 102, 61, 94)
    ctx.bezierCurveTo(73, 89, 79, 97, 85, 94)
    ctx.bezierCurveTo(77, 102, 70, 94, 62, 98)
    ctx.bezierCurveTo(39, 107, 32, 93, 18, 96)
    ctx.closePath(); ctx.fill()
  }

  function sun(ctx, x, y, size, face, rim) {
    ctx.save(); ctx.translate(x, y); ctx.scale(size, size)
    ctx.fillStyle = rim
    ctx.beginPath(); ctx.arc(0, 0, 9, 0, 2 * Math.PI); ctx.fill()
    ctx.fillStyle = face
    ctx.beginPath(); ctx.arc(0, 0, 7.23, 0, 2 * Math.PI); ctx.fill()
    ctx.beginPath(); ctx.lineWidth = 3.4; ctx.lineCap = "round"
    ctx.strokeStyle = rim
    for (let i = 0; i < 8; ++i) {
      const angle = i * Math.PI / 4
      const dx = Math.cos(angle), dy = Math.sin(angle)
      ctx.moveTo(13 * dx, 13 * dy); ctx.lineTo(17 * dx, 17 * dy)
    }
    ctx.stroke(); ctx.restore()
  }

  function moon(ctx, x, y, size, face, rim) {
    ctx.save(); ctx.translate(x, y); ctx.scale(size, size)
    ctx.beginPath(); ctx.moveTo(-5, -12.6)
    ctx.bezierCurveTo(4.5, -15.8, 14, -9.2, 14, 0)
    ctx.bezierCurveTo(14, 10.6, 4.3, 16.1, -2.7, 13.8)
    ctx.quadraticCurveTo(-7.4, 12.7, -10.3, 9)
    ctx.bezierCurveTo(0.2, 12, 7.8, 4.5, 5.4, -4.4)
    ctx.quadraticCurveTo(3.0, -10.8, -5, -12.6)
    ctx.closePath()
    ctx.fillStyle = face; ctx.fill()
    ctx.strokeStyle = rim; ctx.lineWidth = 1.27
    ctx.lineJoin = "round"; ctx.stroke(); ctx.restore()
  }

  function star(ctx, x, y, size) {
    ctx.save(); ctx.translate(x, y); ctx.scale(size, size)
    ctx.beginPath(); ctx.moveTo(0, -1)
    ctx.quadraticCurveTo(0.15, -0.15, 1, 0)
    ctx.quadraticCurveTo(0.15, 0.15, 0, 1)
    ctx.quadraticCurveTo(-0.15, 0.15, -1, 0)
    ctx.quadraticCurveTo(-0.15, -0.15, 0, -1)
    ctx.closePath(); ctx.fill(); ctx.restore()
  }

  onPaint: {
    const ctx = getContext("2d")
    ctx.reset(); ctx.clearRect(0, 0, width, height)
    const fit = Math.min(width, height) / 104
    if (fit <= 0) return
    ctx.translate((width - fit * 104) / 2 + 2 * fit, (height - fit * 104) / 2)
    ctx.scale(fit, fit)
    ctx.fillStyle = ink; ctx.strokeStyle = ink
    ctx.save()
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(100, 0); ctx.lineTo(100, 75)
    // Trace the right-to-left ridge to form the lower edge of the sky.
    ctx.lineTo(94, 75); ctx.lineTo(77, 51); ctx.lineTo(70, 57); ctx.lineTo(51, 39)
    ctx.lineTo(35, 57); ctx.lineTo(28, 53); ctx.lineTo(7, 75); ctx.lineTo(0, 75)
    ctx.closePath(); ctx.clip()
    const lightInk = 0.2126 * ink.r + 0.7152 * ink.g + 0.0722 * ink.b > 0.55
    if (period === "night") {
      star(ctx, 47, 12, 5); star(ctx, 46, 26, 3); star(ctx, 87, 37, 4)
      const face = lightInk ? "#d4e3fa" : "#617ab0"
      const rim = lightInk ? "#a9c1e7" : "#49618f"
      moon(ctx, 66, 27 + 67 * (1 - rise), 1.02, face, rim)
    } else if (period === "day") {
      const face = lightInk ? "#ffc765" : "#f7b645"
      const rim = lightInk ? "#e9a64b" : "#a35c1b"
      sun(ctx, 65, 28 + 67 * (1 - rise), 1.05, face, rim)
    }
    ctx.restore()
    landscape(ctx)
  }

  NumberAnimation {
    id: opening
    target: root
    property: "rise"
    from: 0
    to: 1
    duration: root.motionDuration
    easing.type: Easing.OutCubic
  }
}