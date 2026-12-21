pragma ComponentBehavior: Bound
import QtQuick

// Static, tray-sized companion to the full popup landscape.
Canvas {
  id: root
  required property color ink
  property string period: ""

  onInkChanged: requestPaint()
  onPeriodChanged: requestPaint()
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()
  onAvailableChanged: if (available) requestPaint()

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
    ctx.save(); ctx.translate(0, 7.2); ctx.scale(1, 0.9)
    ctx.beginPath(); ctx.moveTo(55, 72)
    ctx.bezierCurveTo(22, 73, 18, 79, 44, 81)
    ctx.bezierCurveTo(66, 83, 56, 90, 38, 87)
    ctx.bezierCurveTo(28, 84, 19, 86, 13, 92)
    ctx.bezierCurveTo(31, 87, 36, 98, 58, 91)
    ctx.bezierCurveTo(74, 85, 78, 96, 89, 89)
    ctx.bezierCurveTo(75, 93, 80, 81, 55, 79)
    ctx.bezierCurveTo(29, 77, 44, 74, 55, 72)
    ctx.closePath(); ctx.fill()
    ctx.restore()
  }

  function sun(ctx, x, y, size) {
    ctx.save(); ctx.translate(x, y); ctx.scale(size, size)
    ctx.beginPath(); ctx.arc(0, 0, 9.6, 0, 2 * Math.PI); ctx.fill()
    ctx.beginPath(); ctx.lineWidth = 4.4; ctx.lineCap = "round"
    for (let i = 0; i < 8; ++i) {
      const angle = i * Math.PI / 4
      const dx = Math.cos(angle), dy = Math.sin(angle)
      ctx.moveTo(12.8 * dx, 12.8 * dy); ctx.lineTo(16.65 * dx, 16.65 * dy)
    }
    ctx.stroke(); ctx.restore()
  }

  function moon(ctx, x, y, size) {
    ctx.save(); ctx.translate(x, y); ctx.scale(size, size)
    ctx.beginPath(); ctx.moveTo(-5, -13)
    ctx.bezierCurveTo(11, -17, 21, 0, 11, 11)
    ctx.bezierCurveTo(6, 17, -3, 17, -10, 11)
    ctx.bezierCurveTo(8, 12, 12, -8, -5, -13)
    ctx.closePath(); ctx.fill(); ctx.restore()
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
    const fit = Math.min(width, height) / 91
    if (fit <= 0) return
    ctx.translate((width - fit * 91) / 2 - 5 * fit, (height - fit * 91) / 2 - 5 * fit)
    ctx.scale(fit, fit)
    ctx.fillStyle = ink; ctx.strokeStyle = ink
    ctx.save()
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(100, 0); ctx.lineTo(100, 75)
    // Trace the right-to-left ridge to form the lower edge of the sky.
    ctx.lineTo(94, 75); ctx.lineTo(77, 51); ctx.lineTo(70, 57); ctx.lineTo(51, 39)
    ctx.lineTo(35, 57); ctx.lineTo(28, 53); ctx.lineTo(7, 75); ctx.lineTo(0, 75)
    ctx.closePath(); ctx.clip()
    if (period === "night") {
      star(ctx, 47, 11, 5.5); star(ctx, 46, 26, 4.2); star(ctx, 87, 36, 4.9)
      moon(ctx, 66, 25, 1.13)
    } else if (period === "day") {
      sun(ctx, 65, 26, 1.12)
    }
    ctx.restore()
    landscape(ctx)
  }

}
