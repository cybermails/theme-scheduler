pragma ComponentBehavior: Bound
import QtQuick

Canvas {
  id: art
  required property bool dark
  property real cornerRadius: 0
  onCornerRadiusChanged: requestPaint()
  readonly property url moonTexture: Qt.resolvedUrl("art/moon.png")
  Component.onCompleted: loadImage(moonTexture)
  onImageLoaded: requestPaint()
  SchedulerSkyDetail { id: details }
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()
  onDarkChanged: requestPaint()
  onPaint: {
    if (width <= 4 || height <= 4) return
    const c = getContext('2d'); c.reset(); c.clearRect(0,0,width,height)
    const w = width, h = height
    const r = Math.min(cornerRadius, h, w / 2)
    // Follow the native card's top corners, with no inset or rounded bottom edge.
    c.beginPath(); c.moveTo(0,h); c.lineTo(0,r)
    c.quadraticCurveTo(0,0,r,0); c.lineTo(w-r,0)
    c.quadraticCurveTo(w,0,w,r); c.lineTo(w,h); c.closePath(); c.clip()
    const sky = c.createLinearGradient(0,0,0,h)
    sky.addColorStop(0, art.dark ? 'rgba(128,149,211,.15)' : 'rgba(215,141,72,.15)')
    sky.addColorStop(1, art.dark ? 'rgba(103,130,174,.21)' : 'rgba(215,141,72,.11)')
    c.fillStyle = sky; c.fillRect(0,0,w,h)
    details.disk(c, w * .64, h * .45, Math.min(22, h * .19), art.dark, isImageLoaded(moonTexture) ? moonTexture : null)
    c.scale(w, h)
    const glow = c.createRadialGradient(.28,.66,0,.28,.66,.34)
    glow.addColorStop(0, art.dark ? 'rgba(150,119,205,0.26)' : 'rgba(215,141,72,0.29)')
    glow.addColorStop(1, 'transparent')
    c.fillStyle = glow; c.fillRect(0,.39,1,.61)
    function ridge(points, hue) {
      c.beginPath(); c.moveTo(0,1)
      for (const p of points) c.lineTo(p[0],p[1])
      c.lineTo(1,1); c.closePath(); c.fillStyle = hue; c.fill()
    }
    ridge([[0,.82],[.16,.72],[.27,.755],[.47,.65],[.55,.68],[.69,.78],[.83,.69],[1,.78]], art.dark ? 'rgba(127,133,204,0.23)' : 'rgba(151,124,168,0.19)')
    ridge([[0,.87],[.14,.80],[.23,.79],[.34,.84],[.45,.81],[.57,.862],[.73,.80],[.85,.76],[1,.80]], art.dark ? 'rgba(94,149,170,0.29)' : 'rgba(86,144,123,0.22)')
    ridge([[0,.91],[.17,.882],[.31,.93],[.43,.876],[.57,.895],[.75,.914],[.9,.85],[1,.88]], art.dark ? 'rgba(68,145,138,0.24)' : 'rgba(92,151,103,0.19)')
    c.beginPath(); c.moveTo(.62,.83)
    c.bezierCurveTo(.70,.86,.39,.88,.45,.91)
    c.bezierCurveTo(.49,.94,.67,.93,.61,.955)
    c.bezierCurveTo(.55,.98,.46,.979,.42,1)
    c.lineTo(.28,1); c.bezierCurveTo(.37,.97,.54,.963,.56,.95)
    c.bezierCurveTo(.58,.936,.44,.94,.42,.915)
    c.bezierCurveTo(.37,.884,.67,.861,.62,.83)
    c.closePath(); c.fillStyle = art.dark ? 'rgba(81,191,199,0.35)' : 'rgba(58,142,169,0.31)'; c.fill()
  }
}