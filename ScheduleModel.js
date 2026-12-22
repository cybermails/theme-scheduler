// Daily schedule in local wall-clock time. Each boundary resets the rotation.
var DAY_MINUTES = 1440
var SLOT_MINUTES = 30
var TIME = /^(?:[01]\d|2[0-3]):[0-5]\d$/

function parseSchedule(text) {
  var rows
  try { rows = JSON.parse(text) } catch (error) { return [] }
  if (!Array.isArray(rows)) return []
  var used = {}
  return rows.filter(function(e) {
    if (!e || e.enabled === false || typeof e.time !== 'string' || !TIME.test(e.time) ||
        (e.period !== 'day' && e.period !== 'night') || used[e.time]) return false
    used[e.time] = true
    return true
  }).sort(function(a, b) { return a.time < b.time ? -1 : 1 })
}

function formatMinute(minutes) {
  return String(Math.floor(minutes / 60)).padStart(2, '0') + ':' + String(minutes % 60).padStart(2, '0')
}

function nowMinute() {
  var d = new Date()
  return formatMinute(d.getHours() * 60 + d.getMinutes())
}

function todayKey() {
  var d = new Date()
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0')
}

function timeToMinutes(time) {
  return Number(time.slice(0, 2)) * 60 + Number(time.slice(3))
}

function slot(schedule, now) {
  var plan = Array.isArray(schedule) ? { boundaries: schedule, intervalMinutes: SLOT_MINUTES } : schedule
  if (!plan || !Array.isArray(plan.boundaries) || !plan.boundaries.length || !TIME.test(now)) return null
  var length = plan.intervalMinutes
  if (!Number.isInteger(length) || length < 5 || length > 720) return null
  var minute = timeToMinutes(now)
  var boundary = null
  var elapsed = Infinity
  var untilNext = Infinity
  plan.boundaries.forEach(function(entry) {
    var offset = minute - timeToMinutes(entry.time)
    if (Number.isInteger(entry.dayOffset)) {
      offset -= DAY_MINUTES * entry.dayOffset
      if (offset < 0) untilNext = Math.min(untilNext, -offset)
    } else {
      offset = (offset + DAY_MINUTES) % DAY_MINUTES
      untilNext = Math.min(untilNext, DAY_MINUTES - offset)
    }
    if (offset >= 0 && offset < elapsed) { elapsed = offset; boundary = entry }
  })
  if (!boundary) return null
  var advance = Math.min(untilNext, length - (elapsed % length))
  return { period: boundary.period, boundary: boundary.time, index: Math.floor(elapsed / length),
           next: formatMinute((minute + advance) % DAY_MINUTES) }
}

function activePeriod(schedule, now) {
  var current = slot(schedule, now)
  return current ? current.period : ''
}

function poolForPeriod(schedule, period) {
  if (schedule.rotationPool === 'light' || schedule.rotationPool === 'dark') return schedule.rotationPool
  return period === 'day' ? 'light' : 'dark'
}

function iconPeriod(schedule, now) {
  var period = activePeriod(schedule, now)
  if (!schedule) return period
  if (schedule.rotationPool === 'light') return 'day'
  if (schedule.rotationPool === 'dark') return 'night'
  return period
}

function themeForSlot(schedule, now, discovered) {
  var current = slot(schedule, now)
  if (!current || !discovered) return ''
  var themes = discovered[poolForPeriod(schedule, current.period)]
  return themes && themes.length ? themes[current.index % themes.length] : ''
}

function nextSlotChange(schedule, now) {
  var current = slot(schedule, now)
  return current ? current.next : ''
}

if (typeof module !== 'undefined') {
  module.exports = { parseSchedule: parseSchedule, slot: slot, activePeriod: activePeriod,
                     iconPeriod: iconPeriod, themeForSlot: themeForSlot, nextSlotChange: nextSlotChange }
}
