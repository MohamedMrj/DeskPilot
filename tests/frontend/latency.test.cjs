const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const source=fs.readFileSync(path.join(__dirname,'../../deskpilot/web/app.js'),'utf8');
const start=source.indexOf('function updateRtt()');
const end=source.indexOf('function show()',start);
assert.ok(start>=0&&end>start,'latency handlers must exist');

function tracker(){
  const sent=[]; const time={value:100}; const value={textContent:''};
  const context=vm.createContext({
    $:id=>id==='rttValue'?value:null,
    performance:{now:()=>time.value},
    send:(type,data)=>{sent.push({type,id:data.id});return true},
  });
  vm.runInContext('let ready=true,rttMs=null,pingCounter=0,pendingPing=null;\n'+source.slice(start,end),context);
  return {context,sent,time,value};
}

test('matching pong displays measured WebSocket round trip',()=>{
  const t=tracker(); vm.runInContext('sendPing()',t.context);
  t.time.value=127.4; vm.runInContext('handlePong(1)',t.context);
  assert.deepEqual(t.sent,[{type:'ping',id:1}]);
  assert.equal(t.value.textContent,'27 ms');
});

test('stale pongs do not replace the current measurement',()=>{
  const t=tracker(); vm.runInContext('sendPing()',t.context);
  t.time.value=110; vm.runInContext('sendPing()',t.context);
  t.time.value=120; vm.runInContext('handlePong(1)',t.context);
  assert.equal(t.value.textContent,'N/A');
  t.time.value=125; vm.runInContext('handlePong(2)',t.context);
  assert.equal(t.value.textContent,'15 ms');
});

test('disconnect clears the reading and ignores late replies',()=>{
  const t=tracker(); vm.runInContext('sendPing();resetPing();handlePong(1)',t.context);
  assert.equal(t.value.textContent,'N/A');
  assert.equal(vm.runInContext('pendingPing',t.context),null);
});

test('no ping is sent before a session is ready',()=>{
  const t=tracker(); vm.runInContext('ready=false;sendPing()',t.context);
  assert.deepEqual(t.sent,[]);
});
