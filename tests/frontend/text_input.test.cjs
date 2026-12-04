const test=require('node:test');
const assert=require('node:assert/strict');
const {createTextInput}=require('../../deskpilot/web/text_input.js');

function editor(options={}){
  const field={value:'',selectionStart:0,selectionEnd:0,setSelectionRange(start,end){this.selectionStart=start;this.selectionEnd=end}};
  const live={checked:false}; const button={disabled:false,textContent:'Send text'};
  const sent=[], notices=[], timers=new Map(); let nextTimer=0;
  const controller=createTextInput({field,live,sendButton:button,
    send:(type,data)=>{sent.push({type,data});return options.sendFails!==true},
    notice:message=>notices.push(message),
    timer:(callback,delay)=>{const id=++nextTimer;timers.set(id,{callback,delay});return id},
    cancelTimer:id=>timers.delete(id),
  });
  function flush(delay){for(const [id,entry] of [...timers])if(entry.delay===delay){timers.delete(id);entry.callback()}}
  function input(value,inputType='insertText',isComposing=false){field.value=value;field.selectionStart=field.selectionEnd=value.length;field.oninput({inputType,isComposing})}
  function event(values){return {...values,cancelable:true,preventDefault(){this.prevented=true}}}
  return {field,live,button,sent,notices,timers,controller,flush,input,event};
}

test('sent draft remains until the matching acknowledgement',()=>{
  const t=editor();t.input('Hello åäö مرحبا');
  assert.equal(t.controller.sendDraft(),true);
  assert.equal(t.field.value,'Hello åäö مرحبا');assert.equal(t.button.disabled,true);
  assert.equal(t.controller.sendDraft(),false);assert.equal(t.sent.length,1);
  assert.equal(t.controller.acknowledge(99),false);assert.equal(t.field.value,'Hello åäö مرحبا');
  assert.equal(t.controller.acknowledge(1),true);
  assert.equal(t.field.value,'');assert.equal(t.button.disabled,false);
});

test('failed or disconnected send keeps the draft and warns before retry',()=>{
  for(const method of ['fail','disconnect']){
    const t=editor();t.input('text');t.controller.sendDraft();
    if(method==='fail')t.controller.fail(1);else t.controller.disconnect();
    assert.equal(t.field.value,'text');assert.equal(t.button.disabled,true);
    assert.match(t.notices.at(-1),/Check the PC/i);
    assert.equal(t.controller.sendDraft(),false);assert.equal(t.sent.length,1);
    t.controller.confirmReviewed();assert.equal(t.button.disabled,false);
  }
});

test('timeout preserves text and ignores a late acknowledgement',()=>{
  const t=editor();t.input('draft');t.controller.sendDraft();t.flush(10000);
  assert.equal(t.field.value,'draft');assert.equal(t.controller.acknowledge(1),false);
  assert.equal(t.controller.needsReview(),true);assert.equal(t.button.disabled,true);
  assert.match(t.notices.at(-1),/Check the PC/i);
});

test('editing a manually sent draft before acknowledgement never erases it',()=>{
  const t=editor();t.input('first');t.controller.sendDraft();t.input('revised');t.controller.acknowledge(1);
  assert.equal(t.field.value,'revised');assert.equal(t.controller.needsReview(),true);assert.match(t.notices.at(-1),/Review this draft/i);
});

test('native empty-field Backspace is sent once across keyboard and input events',()=>{
  const t=editor();const key=t.event({key:'Backspace',isComposing:false});
  const before=t.event({inputType:'deleteContentBackward',isComposing:false});
  t.field.onkeydown(key);t.field.onbeforeinput(before);t.field.oninput({inputType:'deleteContentBackward',isComposing:false});
  assert.equal(key.prevented,true);assert.equal(before.prevented,true);
  assert.deepEqual(t.sent,[{type:'keys',data:{keys:['backspace']}}]);
  t.flush(0);t.field.onbeforeinput(t.event({inputType:'deleteContentBackward',isComposing:false}));
  assert.equal(t.sent.length,2);
});

test('deleting the last local draft character does not delete on the PC',()=>{
  const t=editor();t.input('x');t.input('','deleteContentBackward');
  assert.deepEqual(t.sent,[]);
});

test('a failed WebSocket send preserves the draft without creating a pending request',()=>{
  const t=editor({sendFails:true});t.input('draft');
  assert.equal(t.controller.sendDraft(),false);assert.equal(t.field.value,'draft');
  assert.equal(t.controller.isPending(),false);assert.equal(t.button.disabled,false);
});

test('Backspace during composition never sends a remote deletion',()=>{
  const t=editor();t.field.oncompositionstart();
  t.field.onkeydown(t.event({key:'Backspace',isComposing:true}));
  t.field.onbeforeinput(t.event({inputType:'deleteContentBackward',isComposing:true}));
  assert.deepEqual(t.sent,[]);
});

test('explicit PC Backspace is blocked while a text send is pending',()=>{
  const t=editor();t.input('x');t.controller.sendDraft();assert.equal(t.controller.backspace(),false);
  assert.deepEqual(t.sent.map(item=>item.type),['text']);
});

test('explicit PC Delete and Enter send only those keys',()=>{
  const t=editor();assert.equal(t.controller.remoteKey('delete'),true);assert.equal(t.controller.remoteKey('enter'),true);
  assert.equal(t.controller.remoteKey('unexpected'),false);
  assert.deepEqual(t.sent,[{type:'keys',data:{keys:['delete']}},{type:'keys',data:{keys:['enter']}}]);
});

test('native empty-field forward Delete is sent only once',()=>{
  const t=editor();t.field.onkeydown(t.event({key:'Delete',isComposing:false}));
  t.field.onbeforeinput(t.event({inputType:'deleteContentForward',isComposing:false}));
  t.field.oninput({inputType:'deleteContentForward',isComposing:false});
  assert.deepEqual(t.sent,[{type:'keys',data:{keys:['delete']}}]);
});

test('live input buffers additional characters until acknowledgement',()=>{
  const t=editor();t.live.checked=true;t.input('a');t.input('ab');
  assert.equal(t.sent.length,1);t.controller.acknowledge(1);
  assert.equal(t.field.value,'b');assert.equal(t.sent.length,2);assert.equal(t.sent[1].data.text,'b');
  t.controller.acknowledge(2);assert.equal(t.field.value,'');
});

test('composition is not sent until it finishes and final input is not duplicated',()=>{
  const t=editor();t.live.checked=true;t.field.oncompositionstart();t.input('مرحبا','insertCompositionText',true);
  assert.equal(t.sent.length,0);assert.equal(t.controller.sendDraft(),false);
  t.field.oncompositionend();t.input('مرحبا','insertText');t.flush(0);
  assert.equal(t.sent.length,1);assert.equal(t.sent[0].data.text,'مرحبا');
  t.controller.acknowledge(1);assert.equal(t.field.value,'');
});

test('an acknowledgement during composition waits before changing the field',()=>{
  const t=editor();t.live.checked=true;t.input('a');t.field.oncompositionstart();t.input('a中','insertCompositionText',true);
  t.controller.acknowledge(1);assert.equal(t.field.value,'a中');assert.equal(t.sent.length,1);
  t.field.oncompositionend();t.flush(0);assert.equal(t.field.value,'中');assert.equal(t.sent[1].data.text,'中');
});

test('ambiguous replacements pause live typing and keep the draft',()=>{
  const t=editor();t.live.checked=true;t.input('corrected','insertReplacementText');
  assert.equal(t.live.checked,false);assert.equal(t.field.value,'corrected');assert.equal(t.sent.length,0);
  assert.match(t.notices.at(-1),/review the draft/i);
});

test('live edits away from the end pause instead of resending changed text',()=>{
  const t=editor();t.live.checked=true;t.input('a');t.input('ab');
  t.field.selectionStart=t.field.selectionEnd=0;t.controller.acknowledge(1);
  assert.equal(t.live.checked,false);assert.equal(t.field.value,'ab');assert.equal(t.sent.length,1);
  assert.match(t.notices.at(-1),/Review this draft/i);
});

test('live paste sends a single acknowledged request',()=>{
  const t=editor();t.live.checked=true;t.input('pasted åäö','insertFromPaste');
  assert.equal(t.sent.length,1);assert.equal(t.sent[0].data.text,'pasted åäö');
  t.controller.acknowledge(1);assert.equal(t.field.value,'');assert.equal(t.sent.length,1);
});

test('oversized text stays in the draft and is not sent',()=>{
  const t=editor();t.input('🙂'.repeat(4001));assert.equal(t.controller.sendDraft(),false);
  assert.equal(t.sent.length,0);assert.equal(Array.from(t.field.value).length,4001);
});
