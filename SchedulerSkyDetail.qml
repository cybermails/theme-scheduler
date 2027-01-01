pragma ComponentBehavior: Bound
import QtQuick

QtObject {
  function disk(c, x, y, r, dark, moonTexture) {
    c.save(); c.translate(x, y)
    const aura = c.createRadialGradient(0, 0, r * .65, 0, 0, r * 2.05)
    aura.addColorStop(0, dark ? 'rgba(128,169,225,.16)' : 'rgba(233,160,71,.18)')
    aura.addColorStop(1, 'transparent')
    c.fillStyle = aura; c.fillRect(-r * 2.1, -r * 2.1, r * 4.2, r * 4.2)
    if (dark) {
      if (moonTexture) {
        c.globalAlpha = .93
        c.drawImage(moonTexture, -r, -r, 2*r, 2*r)
      }
    } else {
      const sun = c.createRadialGradient(-r*.20,-r*.26,0,0,0,r)
      sun.addColorStop(0,'#fff4cd')
      sun.addColorStop(.67,'#f9ce84')
      sun.addColorStop(1,'#dfa956')
      c.beginPath(); c.arc(0,0,r,0,2*Math.PI); c.fillStyle = sun; c.fill()
      c.beginPath(); c.arc(0,0,r-.5,0,2*Math.PI)
      c.lineWidth = .75; c.strokeStyle = '#b98549'; c.stroke()
    }
    c.restore()
  }
}
