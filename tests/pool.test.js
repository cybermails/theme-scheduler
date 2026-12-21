const test = require('node:test');
const assert = require('node:assert/strict');
const model = require('../ScheduleModel.js');
const discovery = {light: ['dawn'], dark: ['dusk']};
const plan = {rotationPool:'light', intervalMinutes:30, boundaries:[{time:'08:00',period:'day'},{time:'18:00',period:'night'}]};
test('light-only uses light themes at night without changing the next boundary slot', () => {
    assert.equal(model.themeForSlot(plan, '18:00', discovery), 'dawn');
    assert.equal(model.nextSlotChange(plan, '18:00'), '18:30');
});
test('dark-only uses dark themes during the day', () => {
    assert.equal(model.themeForSlot({...plan, rotationPool:'dark'}, '08:00', discovery), 'dusk');
});
