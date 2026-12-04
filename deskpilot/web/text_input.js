(function (root) {
  'use strict';

  function createTextInput({field, live, sendButton, send, notice, onReviewChange=()=>{}, timer=setTimeout, cancelTimer=clearTimeout}) {
    let composing=false, lastValue=field.value, requestCounter=0, pending=null;
    let deleteHandled=false, deleteTimer=null, reviewNeeded=false;

    function setPending(value) {
      pending=value;
      sendButton.disabled=!!value||reviewNeeded;
      sendButton.textContent=value?'Sending…':'Send text';
    }
    function requireReview(message){
      if(pending)cancelTimer(pending.timeout);
      reviewNeeded=true;live.checked=false;onReviewChange(true);setPending(null);notice(message);
    }
    function confirmReviewed(){
      reviewNeeded=false;onReviewChange(false);setPending(pending);
    }
    function markDeleteHandled() {
      deleteHandled=true;
      if(deleteTimer!==null)cancelTimer(deleteTimer);
      deleteTimer=timer(()=>{deleteHandled=false;deleteTimer=null},0);
    }
    function remoteKey(key) {
      if(!['backspace','delete','enter'].includes(key))return false;
      if(composing){notice('Finish composing text before sending a PC key.');return false}
      if(pending){notice('Wait for the current text to finish sending.');return false}
      return send('keys',{keys:[key]});
    }
    function backspace(){return remoteKey('backspace')}
    function sendDraft(snapshot=field.value, automatic=false) {
      if(composing){notice('Finish composing text before sending.');return false}
      if(pending){notice('Wait for the current text to finish sending.');return false}
      if(reviewNeeded){notice('Check the PC and confirm before sending again.');return false}
      if(!snapshot){if(!automatic)notice('Enter text first.');return false}
      if(snapshot.length>8000||Array.from(snapshot).length>4000){live.checked=false;notice('Text is too long. Send at most 4,000 characters at a time.');return false}
      const request_id=++requestCounter;
      if(!send('text',{text:snapshot,request_id}))return false;
      const item={request_id,snapshot,automatic,acknowledged:false,timeout:null};
      setPending(item);
      item.timeout=timer(()=>{
        if(pending!==item)return;
        requireReview('No confirmation received. Check the PC before sending again.');
      },10000);
      return true;
    }
    function applyAcknowledgement() {
      if(!pending||!pending.acknowledged||composing)return;
      const item=pending; cancelTimer(item.timeout); setPending(null);
      if(field.value===item.snapshot) {
        field.value='';lastValue='';
      } else if(item.automatic&&field.value.startsWith(item.snapshot)&&
                field.selectionStart===field.value.length&&field.selectionEnd===field.value.length) {
        field.value=field.value.slice(item.snapshot.length);lastValue=field.value;
        if(field.setSelectionRange)field.setSelectionRange(field.value.length,field.value.length);
      } else {
        lastValue=field.value;
        requireReview('Earlier text was sent. Review this draft before sending it again.');
        return;
      }
      if(item.automatic&&live.checked&&field.value)sendDraft(field.value,true);
      else if(!item.automatic)notice('Text sent. Check the target window.');
    }
    function acknowledge(id) {
      if(!pending||pending.request_id!==id)return false;
      pending.acknowledged=true;
      // The server accepted the input; don't report an ack timeout during IME composition.
      cancelTimer(pending.timeout);
      applyAcknowledgement();
      return true;
    }
    function fail(id) {
      if(!pending||pending.request_id!==id)return false;
      cancelTimer(pending.timeout);
      requireReview('Text may be partly sent. Check the PC before trying again.');
      return true;
    }
    function disconnect() {
      if(!pending)return;
      cancelTimer(pending.timeout);
      requireReview('Connection lost while sending. Check the PC before trying again.');
    }

    field.oncompositionstart=()=>{composing=true};
    field.oncompositionend=()=>{
      composing=false;
      timer(()=>{
        if(composing)return;
        if(pending&&pending.acknowledged)applyAcknowledgement();
        else if(live.checked&&!pending&&field.value)sendDraft(field.value,true);
      },0);
    };
    field.onkeydown=event=>{
      const key=event.key==='Backspace'?'backspace':event.key==='Delete'?'delete':null;
      if(!key||field.value||composing||event.isComposing)return;
      if(event.cancelable)event.preventDefault();
      markDeleteHandled();remoteKey(key);
    };
    field.onbeforeinput=event=>{
      const key=event.inputType==='deleteContentBackward'?'backspace':event.inputType==='deleteContentForward'?'delete':null;
      if(!key||field.value||composing||event.isComposing)return;
      if(event.cancelable)event.preventDefault();
      if(!deleteHandled){markDeleteHandled();remoteKey(key)}
    };
    field.oninput=event=>{
      const current=field.value;
      const key=event.inputType==='deleteContentBackward'?'backspace':event.inputType==='deleteContentForward'?'delete':null;
      if(key&&!current&&!lastValue&&!composing&&!event.isComposing&&!deleteHandled){
        markDeleteHandled();remoteKey(key);
      }
      lastValue=current;
      if(!live.checked||composing||event.isComposing)return;
      if(['insertReplacementText','insertFromDictation','historyUndo','historyRedo'].includes(event.inputType)){
        requireReview('Automatic editing paused. Check the PC and review the draft.');
        return;
      }
      if(!pending&&current)sendDraft(current,true);
    };
    live.onchange=()=>{
      if(live.checked&&reviewNeeded){
        live.checked=false;
        notice('Check the PC and confirm before enabling live typing.');
      } else if(live.checked&&(field.value||pending||composing)){
        live.checked=false;
        notice('Send or clear the current draft before enabling live typing.');
      } else if(live.checked)notice('Live typing is experimental. Use draft mode for corrections or dictation.');
    };
    return {sendDraft,backspace,remoteKey,acknowledge,fail,disconnect,confirmReviewed,isPending:()=>!!pending,needsReview:()=>reviewNeeded};
  }

  root.DeskPilotTextInput={createTextInput};
  if(typeof module!=='undefined'&&module.exports)module.exports={createTextInput};
})(globalThis);
