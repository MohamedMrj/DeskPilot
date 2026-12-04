const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../../deskpilot/web/app.js'),'utf8');
const start=source.indexOf('function migrateLayouts()');
const end=source.indexOf('\nlet layouts=',start);
assert.ok(start>=0&&end>start,'layout migration must exist');
function migrate(saved){
  const context=vm.createContext({load:(key,fallback)=>key in saved?saved[key]:fallback});
  return vm.runInContext(source.slice(start,end)+';migrateLayouts()',context);
}
test('existing macros migrate into the first layout page without loss',()=>{
  const out=migrate({macros:[{name:'Address bar',chords:[['ctrl','l']]},{name:'Two',chords:[['alt','tab'],['enter']]}]});
  assert.equal(out.length,1);
  assert.deepEqual(JSON.parse(JSON.stringify(out[0].buttons)),[{label:'Address bar',chords:[['ctrl','l']]},{label:'Two',chords:[['alt','tab'],['enter']]}]);
});
test('saved layouts win over macros, and empty or invalid data falls back to one empty page',()=>{
  const saved=[{name:'Work',buttons:[]},{name:'Play',buttons:[]}];
  assert.equal(migrate({layouts:saved,macros:[{name:'x',chords:[['a']]}]}).length,2);
  for(const bad of [[],'oops',{}]){const out=migrate({layouts:bad});assert.equal(out.length,1);assert.equal(out[0].buttons.length,0)}
});
