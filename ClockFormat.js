// Keep stored times canonical; convert at the popup boundary.
function toCanonical(value) {
  if (typeof value !== 'string') return ''
  var text = value.trim()
  if (/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(text)) return text
  var match = /^(0?[1-9]|1[0-2]):([0-5][0-9])\s*(AM|PM)$/i.exec(text)
  if (!match) return ''
  var hour = Number(match[1]) % 12 + (match[3].toUpperCase() === 'PM' ? 12 : 0)
  return (hour < 10 ? '0' : '') + hour + ':' + match[2]
}

function toDisplay(value) {
  var time = toCanonical(value)
  if (!time) return ''
  var hour = Number(time.slice(0, 2))
  return (hour % 12 || 12) + time.slice(2) + (hour < 12 ? ' AM' : ' PM')
}

if (typeof module !== 'undefined') module.exports = {toCanonical, toDisplay}
