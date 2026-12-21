const test = require('node:test');
const assert = require('node:assert/strict');
const model = require('../ScheduleModel.js');
const pools = { light: ['dawn', 'noon'], dark: ['dusk', 'night'] };
const schedule = model.parseSchedule(JSON.stringify([
  {time: '18:00', period: 'night'}, {time: '08:00', period: 'day'},
  {time: '24:00', period: 'day'}, {time: '23:59', period: 'day', enabled: false}
]));
test('uses local boundary slots in chronological order', () => {
  for (const [time, theme] of [['07:59','night'],['08:00','dawn'],['08:29','dawn'],['08:30','noon'],['18:00','dusk'],['00:00','dusk']]) {
    assert.equal(model.themeForSlot(schedule, time, pools), theme);
  }
});
test('next change respects off-grid and midnight boundaries', () => {
  const custom = model.parseSchedule('[{"time":"00:00","period":"day"},{"time":"18:15","period":"night"}]');
  assert.equal(model.nextSlotChange(custom, '18:00'), '18:15');
  assert.equal(model.nextSlotChange(custom, '23:59'), '00:00');
  assert.equal(model.nextSlotChange(custom, '00:01'), '00:30');
});
test('empty or disabled schedule and empty pool are no-ops', () => {
  const empty = model.parseSchedule('[{"time":"00:00","period":"day","enabled":false}]');
  assert.equal(model.themeForSlot(empty, '00:00', pools), '');
  assert.equal(model.nextSlotChange(empty, '00:00'), '');
  assert.equal(model.themeForSlot(schedule, '19:00', {light:[],dark:[]}), '');
});

test('custom intervals and dated solar boundaries cross midnight without resetting', () => {
  const fixed = {intervalMinutes: 15, boundaries: schedule};
  assert.equal(model.themeForSlot(fixed, '08:15', pools), 'noon');
  const solar = {intervalMinutes: 20, boundaries: [
    {time:'18:55', period:'night', dayOffset:-1}, {time:'06:07', period:'day', dayOffset:0},
    {time:'19:03', period:'night', dayOffset:0}, {time:'06:05', period:'day', dayOffset:1}
  ]};
  assert.equal(model.slot(solar, '00:01').boundary, '18:55');
  assert.equal(model.nextSlotChange(solar, '00:01'), '00:15');
  assert.equal(model.nextSlotChange(solar, '06:00'), '06:07');
  assert.equal(model.themeForSlot(solar, '06:07', pools), 'dawn');
});
