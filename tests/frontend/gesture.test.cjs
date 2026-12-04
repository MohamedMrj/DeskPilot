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

function enable(t,...names){for(const n of names)t.elements[n]={checked:true}}
const sv=(t,name)=>vm.runInContext(name,t.context);
function frameOnce(t){vm.runInContext("(()=>{let z=Math.trunc(sz);if(z){send('zoom',{y:z});sz-=z}})()",t.context)}

test('pinching apart zooms in and does not scroll',()=>{
  const t=touchpad(); enable(t,'pinch');
  t.pad.onpointerdown(t.event(1,100,100)); t.pad.onpointerdown(t.event(2,200,100));
  for(let i=1;i<=12;i++){t.pad.onpointermove(t.event(1,100-i*3,100));t.pad.onpointermove(t.event(2,200+i*3,100))}
  assert.ok(sv(t,'sz')>1,'zoom accumulates');
  assert.equal(sv(t,'sx')+sv(t,'sy'),0);
  frameOnce(t);
  assert.ok(t.sent.some(m=>m.type==='zoom'&&m.data.y>0));
});

test('pinching together zooms out',()=>{
  const t=touchpad(); enable(t,'pinch');
  t.pad.onpointerdown(t.event(1,50,100)); t.pad.onpointerdown(t.event(2,250,100));
  for(let i=1;i<=12;i++){t.pad.onpointermove(t.event(1,50+i*3,100));t.pad.onpointermove(t.event(2,250-i*3,100))}
  assert.ok(sv(t,'sz')<-1);
});

test('two fingers moving together still scroll when pinch is enabled',()=>{
  const t=touchpad(); enable(t,'pinch');
  t.pad.onpointerdown(t.event(1,100,100)); t.pad.onpointerdown(t.event(2,200,100));
  for(let i=1;i<=12;i++){t.pad.onpointermove(t.event(1,100,100+i*4));t.pad.onpointermove(t.event(2,200,100+i*4))}
  assert.ok(sv(t,'sy')>1,'scrolls');
  assert.equal(sv(t,'sz'),0);
});

test('three-finger swipe sends one app-switch, Task View or desktop shortcut',()=>{
  const run=(dx,dy)=>{const t=touchpad(); enable(t,'threeFinger');
    for(const id of [1,2,3])t.pad.onpointerdown(t.event(id,100+id*30,200));
    for(let i=1;i<=10;i++)for(const id of [1,2,3])t.pad.onpointermove(t.event(id,100+id*30+dx*i/10,200+dy*i/10));
    for(const id of [1,2,3])t.pad.onpointerup(t.event(id));
    return t.sent.filter(m=>m.type==='keys').map(m=>m.data.keys.join('+'))};
  assert.deepEqual(run(200,0),['alt+tab']);
  assert.deepEqual(run(-200,0),['alt+tab']);
  assert.deepEqual(run(0,-200),['win+tab']);
  assert.deepEqual(run(0,200),['win+d']);
});

test('three-finger swipe is ignored when disabled and a three-finger tap never clicks',()=>{
  const t=touchpad();
  for(const id of [1,2,3])t.pad.onpointerdown(t.event(id,100+id*30,200));
  for(let i=1;i<=10;i++)for(const id of [1,2,3])t.pad.onpointermove(t.event(id,100+id*30+20*i,200));
  for(const id of [1,2,3])t.pad.onpointerup(t.event(id));
  assert.deepEqual(t.sent,[]);
  const u=touchpad();
  for(const id of [1,2,3])u.pad.onpointerdown(u.event(id,10*id,10)); for(const id of [1,2,3])u.pad.onpointerup(u.event(id));
  assert.deepEqual(u.sent,[]);
});

test('edge strip scrolls instead of moving the cursor, and only on the right edge',()=>{
  const t=touchpad(); enable(t,'edgeScroll'); t.pad.getBoundingClientRect=()=>({right:300});
  t.pad.onpointerdown(t.event(1,280,100)); t.pad.onpointermove(t.event(1,280,160));
  assert.ok(sv(t,'sy')>5); assert.equal(sv(t,'dy'),0);
  const u=touchpad(); enable(u,'edgeScroll'); u.pad.getBoundingClientRect=()=>({right:300});
  u.pad.onpointerdown(u.event(1,100,100)); u.pad.onpointermove(u.event(1,100,160));
  assert.equal(sv(u,'sy'),0); assert.ok(sv(u,'dy')>0);
});

test('long press right-clicks only when enabled and the finger stayed still',()=>{
  const t=touchpad(); enable(t,'longPress'); t.time.value=1000;
  t.pad.onpointerdown(t.event(1,50,50)); t.time.value=1700; t.pad.onpointerup(t.event(1));
  assert.deepEqual(t.sent.map(m=>[m.type,m.data?.button]),[['click','right']]);
  const u=touchpad(); u.time.value=1000;
  u.pad.onpointerdown(u.event(1,50,50)); u.time.value=1700; u.pad.onpointerup(u.event(1));
  assert.deepEqual(u.sent,[]);
  const m=touchpad(); enable(m,'longPress'); m.time.value=1000;
  m.pad.onpointerdown(m.event(1,50,50)); m.pad.onpointermove(m.event(1,90,50)); m.time.value=1700; m.pad.onpointerup(m.event(1));
  assert.ok(!m.sent.some(x=>x.type==='click'));
});
