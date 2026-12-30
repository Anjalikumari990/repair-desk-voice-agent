const $ = id => document.getElementById(id);
const text = (tag, value, cls='') => {
  const el = document.createElement(tag);
  el.textContent = value;
  el.className = cls;
  return el;
};
const same = (a,b) => a && b && a[0]===b[0] && a[1]===b[1];
let base, docs, selected, choice, recording, active=false;
const nameOf = d => base.names[d.id-1];
const kind = d => d.action==='urgent'?'urgent':d.human?'hold':d.action;
const reserved = d => d.assignment || (d.human && d.original);
const title = d => ({standby:'Standby visit',urgent:'Urgent review',hold:'On hold',book:'Confirmed',wait:'Waiting',cancel:'Cancelled'})[kind(d)];
const windowLabel = s => s.split('-').map(x=>x+':00').join(' – ');
const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate()+1);
$('date').textContent=tomorrow.toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long'});

function render(){
  $('stats').replaceChildren();
  for(const [label,count] of [['Scheduled',docs.filter(d=>d.assignment).length],['In review',docs.filter(d=>d.human).length],['Waiting',docs.filter(d=>d.action==='wait').length]]){
    let item=text('div',label); item.prepend(text('b',count)); $('stats').append(item);
  }
  let grid=$('calendar');
  grid.replaceChildren(text('div',''));
  for(let n of base.tech){
    let item=text('div',n,'tech');item.prepend(text('i',n[0]));grid.append(item);
  }
  for(let s of base.slots){
    let [a,b]=s.split('-'), time=text('div',b+':00','time');
    time.prepend(text('b',a+':00')); grid.append(time);
    for(let t=1;t<=3;t++){
      const d=docs.find(x=>same(reserved(x),[t,s]));
      if(!d){grid.append(text('div','Open','cell open'));continue;}
      let item=text('button',nameOf(d),'cell '+kind(d)+(selected===d.id?' selected':''));
      item.append(text('span',kind(d)==='book'?d.details.problem:title(d)));
      item.title=d.reason;item.onclick=()=>select(d.id);grid.append(item);
    }
  }
  queue();
}
function queue(){
  let q=$('queue'), filter=$('filter').value;q.replaceChildren();
  const list=docs.filter(d=>filter==='all'||(filter==='human'?d.human:d.action==='wait')).sort((a,b)=>Number(b.action==='urgent')-Number(a.action==='urgent'));
  for(const d of list){
    const item=text('button','');
    item.append(text('b',nameOf(d),kind(d)),text('span',d.reason),text('span','→'));
    item.onclick=()=>select(d.id); q.append(item);
  }
  if(!list.length)q.textContent='Nothing pending.';
}
function show(d){
  $('steps').replaceChildren();
  const path=d.id>10?['Waitlist']:['Call'];
  if(['1','3'].includes(d.key))path.push('Details');
  path.push('Decision');
  if(d.human)path.push('Staff');
  $('flow').replaceChildren();
  path.forEach((stage,i)=>{
    if(i)$('flow').append(' → ');
    const node=text('span',stage,stage==='Staff'?'escalate':'');
    node.style.animationDelay=i*100+'ms';
    $('flow').append(node);
  });
  function step(label,body){
    const line=text('div','');line.append(text('b',label),text('span',body));$('steps').append(line);
  }
  if(d.id<=10)step('01  Call',({'1':'Confirmed','2':'Cancelled','3':'Move requested','7':'Invalid key','':'No answer'})[d.key]);
  if(d.details?.problem)step('02  Details',[d.details.problem,d.details.landmark,d.details.slot].filter(Boolean).join(' · '));
  if(d.answer)step('FAQ',d.answer);
  step(d.human?'Handoff':'Decision',d.reason);
  if(d.assignment)step('Visit',base.tech[d.assignment[0]-1]+' · '+windowLabel(d.assignment[1]));
  $('json').textContent=JSON.stringify(d,null,2);
}
function key(k){
  choice=k;
  for(let el of $('choices').children)el.setAttribute('aria-pressed',el.dataset.key===k);
  $('fields').hidden=!['1','3'].includes(k);
}
function select(i){
  if(active)return;
  recording?.abort(); recording=null;
  $("mic").textContent="● Dictate"; selected=i;
  let d=docs[i-1];$('customer').value=i;
  $('notice').textContent=d.suppressed?'Opted out. Further calls are blocked.':i>10?'Standby customers are matched automatically.':'';
  $('run').disabled=!!d.suppressed||i>10||d.action==="cancel";
  $('reply').value=(d.reply||'').replace(/,?\s*\d\d-\d\d$/,'');
  $('slot').value=d.details?.slot||'';
  $('question').value=d.question||'';
  if(d.action==="cancel")$("notice").textContent="Visit cancelled. Reset the demo to replay.";
  $('choices').hidden=i>10;
  $('choices').style.display=i>10?'none':'flex';
  $('speak').disabled=$('run').disabled;
  key(d.key??'1');render();show(d);
  if(i>10)$('fields').hidden=true;
}
function reset(){
  if(active)return;
  docs=structuredClone(base.docs);
  $('filter').value='human';
  select(1);
}

// Static hosting runs this limited, deterministic equivalent of the call rules.
function preview(input){
  let {id,key,reply,question,original,occupied}=input;
  let d={id,key,reply,question,original};
  const done=(action,reason,more={})=>({...d,action,reason,human:!['book','cancel'].includes(action),...more});
  if(key==='2')return done('cancel','Visit cancelled. Window released.');
  if(!['1','3'].includes(key))return done('human',key?'Invalid key. Staff review needed.':'No answer. Hold for review.');
  let t=reply+' '+question;
  d.suppressed=/do not call|don.t call|stop calling|कॉल मत|फोन मत|call mat/i.test(t);
  if(/burn|smoke|fire|spark|जलने|धुआ|चिंगारी|jalne/i.test(t))return done('urgent','Possible hazard. Immediate human review required.');
  if(d.suppressed)return done('opt_out','We will stop calling.');
  if(/not be home|won.t be home|not home|unavailable|घर पर नहीं|ghar par nahi/i.test(t))return done('unavailable','Customer will be away. Arrange another date.');
  if(/cancel|रद्द/i.test(t))return done('cancel','Visit cancelled. Window released.');
  if(/maybe|after lunch|शायद|कभी|or later/i.test(t))return done('unclear','Time uncertain. Please clarify with staff.');
  if(!question && reply.includes('?'))return done('human','Please enter the question separately for review.');
  if(question){
    let faq=[[/inspection|visit fee|जाँच|जांच/i,'The inspection fee is INR 250.'],[/working hours|opening hours|कब खुल/i,'Visits run from 9 am to 6 pm.'],[/payment|pay by|upi|भुगतान/i,'We accept cash and UPI.'],[/filter cleaning|फिल्टर सफाई/i,'Filter cleaning costs INR 150 extra.']];
    let hits=faq.filter(([p])=>p.test(question));
    if(hits.length!==1||/repair cost|total|estimate|parts|warranty|मरम्मत|\band\b/i.test(question))return done('human','I don’t know that answer. A person will follow up.');
    d.answer=hits[0][1];
  }
  let parts=reply.split(/[,;।\n]/).map(x=>x.trim());
  let slots=base.slots.filter(x=>reply.includes(x));
  let problem=/leak|cool|broken|noise|spin|drain|working|ठंडा|आवाज़|लीक|खराब|पानी|ख़राब|चल नहीं/i.test(parts[0])?parts[0]:null;
  let landmark=(reply.match(/(?:near |landmark:? |नज़दीक )([^,;।\n]+)/i)?.[1]||reply.match(/([^,;।\n]+?) के पास/)?.[1])?.trim();
  const slot=slots.length===1?slots[0]:null;
  d.details={problem,landmark,slot,intent:'available',urgent:false};
  if(!slot||!problem||!landmark||(key==='3'&&slot===original[1]))return done('human','Missing details or unchanged reschedule time.');
  for(let tech of new Set([original[0],1,2,3])){
    if(!occupied.some(a=>same(a,[tech,slot])))return done('book','Requested window available. Booked '+slot+'.',{assignment:[tech,slot]});
  }
  return done('human','Requested window full. Staff will offer alternatives.');
}
async function call(){
  if(active||selected>10||docs[selected-1].suppressed)return;
  const prior=docs[selected-1], original=reserved(prior);
  if(!original)return;
  const details=['1','3'].includes(choice);
  const input={id:selected,original,key:choice,
    reply:details?[$('reply').value.trim(),$('slot').value].filter(Boolean).join(', '):'',
    question:details?$('question').value.trim():'',
    occupied:docs.filter(d=>d!==prior).map(reserved).filter(Boolean)};
  active=true;recording?.abort();recording=null;
  $('panel').inert=true;$('notice').textContent='Checking response…';
  try{
    let result;
    if(base.engine){
      const res=await fetch('/call',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)});
      if(!res.ok)throw Error();
      result=await res.json();
      if(result.question && result.chat.includes(result.question)){
        const answer=result.chat[result.chat.indexOf(result.question)+1];
        if(answer && answer!==result.reason)result.answer=answer;
      }
    }else result=preview(input);
    if(result.assignment&&input.occupied.some(a=>same(a,result.assignment)))throw Error();
    const next=structuredClone(docs);
    next[selected-1]=result;
    let replacement;
    if(!result.human&&!same(original,result.assignment)){
      replacement=next.find(x=>x.action==='wait'&&base.waiting[x.id]===original[1]);
      if(replacement)Object.assign(replacement,{assignment:original,action:'standby',reason:'First preconfirmed standby matching released window.'});
    }
    docs=next;
    active=false;select(selected);
    if(replacement)$('notice').textContent=nameOf(replacement)+' took the released '+original[1]+' window.';
    if(result.human)$('filter').value='human';
    queue();
    if($('voice').checked)say([result.answer,result.reason].filter(Boolean).join(' '),'en-IN');
  }catch{
    $('notice').textContent='Call failed. Calendar unchanged. Check the local server.';
  }finally{active=false;$('panel').inert=false;}
}
function say(t,lang){
  if(!window.speechSynthesis){$('notice').textContent='Speech playback unavailable.';return;}
  speechSynthesis.cancel();
  const msg=new SpeechSynthesisUtterance(t);msg.lang=lang;
  msg.onerror=e=>{if(!['canceled','interrupted'].includes(e.error))$('notice').textContent='Audio unavailable. Check browser voices.';};
  speechSynthesis.speak(msg);
}
$('speak').onclick=()=>{
  let hi=$('language').value==='hi-IN';
  say(hi?'कल की विज़िट पक्की करने के लिए एक, रद्द करने के लिए दो, समय बदलने के लिए तीन दबाएँ। समस्या, नज़दीकी जगह और समय बताएं।':'Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule. Please tell me the problem and a nearby landmark, then choose a time.',hi?'hi-IN':'en-IN');
};
$('read').onclick=()=>{let d=docs[selected-1];say([d.answer,d.reason].filter(Boolean).join(' '),'en-IN');};
$('mic').onclick=()=>{
  if(recording){recording.stop();return;}
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Speech){$('notice').textContent='Speech input unavailable. Try Chrome or type your reply.';return;}
  window.speechSynthesis?.cancel();
  const mic=new Speech();recording=mic;mic.lang=$('language').value;
  mic.onresult=e=>{
    if(recording!==mic)return;
    $('reply').value=e.results[0][0].transcript.slice(0,440).replace(/\s+near\s+/i,', near ');
    $('notice').textContent='Check the words and select a time before running.';
  };
  mic.onerror=()=>{if(recording===mic)$('notice').textContent='Could not capture speech. Check permission or type instead.';};
  mic.onend=()=>{if(recording===mic){recording=null;$('mic').textContent='● Dictate';}};
  try{mic.start();$('mic').textContent='■ Stop';}catch{recording=null;$('notice').textContent='Dictation unavailable.';}
};
$('export').onclick=()=>{
  const rows=['Technician,Window,Customer,Status'];
  for(let t=1;t<=3;t++)for(let s of base.slots){
    let d=docs.find(x=>same(x.assignment,[t,s]));
    if(d)rows.push([base.tech[t-1],s.replace('-',':00 to ')+':00',nameOf(d),title(d)].join(','));
  }
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([rows.join('\n')],{type:'text/csv'}));a.download='dispatch.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$('choices').onclick=e=>{if(e.target.dataset.key!==undefined)key(e.target.dataset.key);};
$('customer').onchange=e=>select(+e.target.value);
$('filter').onchange=queue;$('run').onclick=call;$('reset').onclick=reset;
async function start(){
  base=await (await fetch('demo.json')).json();
  $('engine').textContent=base.engine||'Browser demo';
  base.names.forEach((n,i)=>$('customer').add(new Option(n+' · '+(i<10?'Visit '+(i+1):'Standby'),i+1)));
  $('slot').add(new Option('Unspecified',''));
  for(let s of base.slots)$('slot').add(new Option(windowLabel(s),s));
  for(const d of base.docs)if(d.question && d.chat.includes(d.question))d.answer=d.chat[d.chat.indexOf(d.question)+1];
  reset();
}
start().catch(()=>{$('notice').textContent='Could not load mock data. Open through the web server.';});
