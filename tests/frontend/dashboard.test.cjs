const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const source=fs.readFileSync(path.join(__dirname,'../../deskpilot/web/app.js'),'utf8');
const start=source.indexOf('async function refresh()');
const end=source.indexOf('setInterval(',start);
assert.ok(start>=0&&end>start,'dashboard refresh handler must exist');

function dashboard(power){
  const ids=['metrics','launcher','power','powerHint','clipSet','clipGet','screenBtn','upload','listFiles'];
  const elements=Object.fromEntries(ids.map(id=>[id,{children:[],hidden:false,disabled:false,
    replaceChildren(){this.children=[]},append(...children){this.children.push(...children)}}]));
  const sent=[]; const errors=[];
  const context=vm.createContext({
    $:id=>elements[id],
    document:{createElement:()=>({children:[],append(...children){this.children.push(...children)}})},
    api:async()=>({json:async()=>({metrics:{},capabilities:{power,clipboard:false,screen:false,files:false},launcher:[]})}),
    buttons:(id,items)=>{elements[id].children=items.map(([label,action])=>({label,action,disabled:false}))},
    send:(type,data)=>sent.push({type,action:data.action}),
    updateRtt:()=>{}, notice:message=>errors.push(message),
  });
  vm.runInContext('let caps={};\n'+source.slice(start,end),context);
  return {context,elements,sent,errors};
}

test('power controls are disabled when capability is unavailable',async()=>{
  const t=dashboard(false); await vm.runInContext('refresh()',t.context);
  assert.equal(t.elements.power.children.length,4);
  assert.ok(t.elements.power.children.every(button=>button.disabled));
  assert.equal(t.elements.powerHint.hidden,false);
  assert.deepEqual(t.errors,[]);
});

test('enabled power controls initiate confirmation rather than executing an action',async()=>{
  const t=dashboard(true); await vm.runInContext('refresh()',t.context);
  assert.ok(t.elements.power.children.every(button=>!button.disabled));
  assert.equal(t.elements.powerHint.hidden,true);
  t.elements.power.children.find(button=>button.label==='lock').action();
  assert.deepEqual(t.sent,[{type:'power_prepare',action:'lock'}]);
});
