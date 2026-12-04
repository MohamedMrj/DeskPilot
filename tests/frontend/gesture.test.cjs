const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../../deskpilot/web/app.js'), 'utf8');
const start = source.indexOf('let points=new Map()');
const end = source.indexOf('function frame()', start);
assert.ok(start >= 0 && end > start, 'touchpad handlers must exist');
const handlers = source.slice(start, end);

function touchpad() {
  const sent = [], removed = [];
  const pad = { addEventListener() {}, setPointerCapture() {} };
  const elements = {
    pad,
    drag: { classList: { remove: value => removed.push(value) } },
    mode: { value: 'Trackpad' }, speed: { value: '1' },
    accel: { value: '0' }, precision: { value: '0.4' },
  };
  const time = { value: 1000 };
  const context = vm.createContext({
    $: id => elements[id], performance: { now: () => time.value },
    send: (type, data) => { sent.push({ type, data }); return true; },
  });
  vm.runInContext('let drag=false;\n' + handlers, context);
  const event = (id, x=0, y=0) => ({ pointerId:id, clientX:x, clientY:y, preventDefault() {} });
  return { pad, sent, removed, time, event, context };
}

test('a first tap shortly after page load does not begin a drag', () => {
  const t=touchpad(); t.time.value=50;
  t.pad.onpointerdown(t.event(1)); t.pad.onpointerup(t.event(1));
  assert.deepEqual(t.sent.map(item => item.type), ['click']);
});

test('cancelling either finger ends the whole gesture and clears pending movement', () => {
  const t=touchpad();
  t.pad.onpointerdown(t.event(1)); t.pad.onpointerdown(t.event(2));
  t.pad.onpointermove(t.event(1,24,24));
  t.pad.onpointercancel(t.event(1)); t.pad.onpointerup(t.event(2));
  assert.deepEqual(t.sent.map(item => item.type), ['release']);
  assert.equal(vm.runInContext('points.size',t.context),0);
  assert.equal(vm.runInContext('Math.abs(dx)+Math.abs(dy)+Math.abs(sx)+Math.abs(sy)',t.context),0);
});

test('lost capture during double-tap drag releases the held button', () => {
  const t=touchpad();
  t.pad.onpointerdown(t.event(1)); t.pad.onpointerup(t.event(1));
  t.time.value+=100;
  t.pad.onpointerdown(t.event(2)); t.pad.onlostpointercapture(t.event(2));
  assert.deepEqual(t.sent.map(item => item.type), ['click','hold','release']);
  assert.equal(t.sent[1].data.down,true);
  assert.deepEqual(t.removed,['active']);
});
