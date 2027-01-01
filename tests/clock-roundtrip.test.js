const test = require('node:test');
const assert = require('node:assert/strict');
const clock = require('../ClockFormat.js');

test('midnight and noon have different periods', () => {
  assert.equal(clock.toDisplay('00:00'), '12:00 AM');
  assert.equal(clock.toDisplay('12:00'), '12:00 PM');
});

test('each minute round-trips through the displayed clock', () => {
  for (let minute = 0; minute < 1440; minute++) {
    const hh = String(Math.floor(minute / 60)).padStart(2, '0');
    const mm = String(minute % 60).padStart(2, '0');
    const time = `${hh}:${mm}`;
    assert.equal(clock.toCanonical(clock.toDisplay(time)), time);
  }
});

test('AM/PM input accepts paste and rejects out-of-range values', () => {
  assert.equal(clock.toCanonical(' 6:05pm '), '18:05');
  assert.equal(clock.toCanonical('18:05'), '18:05');
  for (const invalid of ['00:00 AM', '13:01 PM', '8:60 AM', '24:00', '8:30', '', null]) {
    assert.equal(clock.toCanonical(invalid), '');
  }
});
