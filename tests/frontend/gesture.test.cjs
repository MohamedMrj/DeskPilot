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

function touchpad(options = {}) {
  const sent = [], removed = [], notices = [];
  const pad = { addEventListener() {}, setPointerCapture() {} };
  const elements = {
    pad,
    drag: { classList: { remove: value => removed.push(value), toggle() {} } },
    mode: { value: 'Trackpad' }, speed: { value: '1' },
    accel: { value: '0' }, precision: { value: '0.4' }, naturalScroll: { checked: true },
  };
  const time = { value: 1000 };
  const context = vm.createContext({
    $: id => elements[id], performance: { now: () => time.value },
    send: (type, data) => { sent.push({ type, data }); return !(options.rejectMovement && type === 'move'); },
    notice: message => notices.push(message),
  });
  vm.runInContext('let drag=false;\n' + handlers, context);
  const event = (id, x=0, y=0) => ({ pointerId:id, clientX:x, clientY:y, preventDefault() {} });
  return { pad, sent, removed, notices, time, event, context, elements };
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

test('a tap sends pending cursor movement before its click', () => {
  const t=touchpad();
  t.pad.onpointerdown(t.event(1)); t.pad.onpointermove(t.event(1,5,0)); t.pad.onpointerup(t.event(1,5,0));
  assert.deepEqual(t.sent.map(item => item.type), ['move','click']);
  assert.equal(t.sent[0].data.x,5);
});

test('a tap does not click the wrong position when movement cannot be sent', () => {
  const t=touchpad({rejectMovement:true});
  t.pad.onpointerdown(t.event(1)); t.pad.onpointermove(t.event(1,5,0)); t.pad.onpointerup(t.event(1,5,0));
  assert.deepEqual(t.sent.map(item => item.type), ['move']);
  assert.equal(t.notices.length,1);
});

test('a mouse button also sends pending movement before clicking', () => {
  const t=touchpad();
  t.pad.onpointerdown(t.event(1)); t.pad.onpointermove(t.event(1,8,2));
  vm.runInContext("clickAfterMovement('right')",t.context);
  assert.deepEqual(t.sent.map(item => item.type), ['move','click']);
  assert.equal(t.sent[1].data.button,'right');
});

test('drag lock starts after pending movement', () => {
  const t=touchpad();
  vm.runInContext('dx=8; toggleDrag()',t.context);
  assert.deepEqual(t.sent.map(item => item.type), ['move','hold']);
  assert.equal(t.sent[1].data.down,true);
});

test('drag lock refuses to start when pending movement cannot be sent', () => {
  const t=touchpad({rejectMovement:true});
  vm.runInContext('dx=8; toggleDrag()',t.context);
  assert.deepEqual(t.sent.map(item => item.type), ['move']);
  assert.equal(vm.runInContext('drag',t.context),false);
  assert.equal(t.notices.length,1);
});

test('drag release is still sent when pending movement fails', () => {
  const t=touchpad({rejectMovement:true});
  vm.runInContext('drag=true; dx=8; toggleDrag()',t.context);
  assert.deepEqual(t.sent.map(item => item.type), ['move','hold']);
  assert.equal(t.sent[1].data.down,false);
  assert.equal(vm.runInContext('drag',t.context),false);
});

test('a failed double-tap drag does not fall back to an unintended click', () => {
  const t=touchpad({rejectMovement:true});
  t.pad.onpointerdown(t.event(1)); t.pad.onpointerup(t.event(1));
  t.time.value+=100;
  vm.runInContext('dx=8',t.context);
  t.pad.onpointerdown(t.event(2)); t.pad.onpointerup(t.event(2));
  assert.deepEqual(t.sent.map(item => item.type), ['click','move']);
  assert.equal(t.notices.length,1);
});

test('natural scrolling preference reverses both axes', () => {
  const normal=touchpad();
  normal.pad.onpointerdown(normal.event(1)); normal.pad.onpointerdown(normal.event(2));
  normal.pad.onpointermove(normal.event(1,24,24));
  assert.equal(vm.runInContext('sx',normal.context),-1);
  assert.equal(vm.runInContext('sy',normal.context),1);

  const reversed=touchpad(); reversed.elements.naturalScroll.checked=false;
  reversed.pad.onpointerdown(reversed.event(1)); reversed.pad.onpointerdown(reversed.event(2));
  reversed.pad.onpointermove(reversed.event(1,24,24));
  assert.equal(vm.runInContext('sx',reversed.context),1);
  assert.equal(vm.runInContext('sy',reversed.context),-1);
});
