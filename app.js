'use strict';
const el=id=>document.getElementById(id);
const names={burst:'Instant-RUA',native:'Fast-RUA',dflash:'Fast-RUA★',sync:'SPAR-9B',async:'AsyncRUA-9B',turborua:'TurboRUA-4B',rehearse:'Rehearse-4B',datumsft:'Datum-4B-SFT',datumrl:'Datum-4B-RL',sft4:'Fast-RUA-4B-SFT',instant:'Instant-RUA',online:'Online Instant-RUA'};
const {demos,stats}=DATA;
const sec=x=>x.toFixed(2)+' s',mult=x=>x.toFixed(2)+'×',num=(x,d=2)=>x.toFixed(d);
const cap=(n,lo,hi)=>Math.min(hi,Math.max(lo,n));
const byID=id=>demos.find(d=>d.id===id);
const compactClock=matchMedia('(max-width: 375px)');
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
const overviewFilm=el('overviewFilm'),startFilm=el('startFilm');
// Start with native controls if JavaScript is unavailable.
overviewFilm.controls=false;
startFilm.hidden=false;
startFilm.onclick=()=>{
  startFilm.hidden=true;
  overviewFilm.controls=true;
  overviewFilm.focus({preventScroll:true});
  overviewFilm.play().catch(()=>{ /* The native play button remains available. */ });
};
let resumeDemo=false;
overviewFilm.addEventListener('play',()=>{
  resumeDemo=playing;
  if(playing)play(false);
});
overviewFilm.addEventListener('pause',()=>{
  if(resumeDemo&&!el('reel').open&&overviewFilm.paused)play(true);
  resumeDemo=false;
});
let demo, baseline='native', panes=[],time=0,playing=false,until=0,prev=0,rate=4,version=0;
let hardOnly=true;
const images=new Map();
// Keep compressed frames in memory only for the active pair. Replaying a long
// task can then reuse earlier frames without downloading the whole trial again.
let album=new Map(),onScreen=true;
const chunks=new Map();
if('IntersectionObserver' in window){
  new IntersectionObserver(entries=>{onScreen=entries[0].isIntersecting;prev=performance.now()}).observe(el('match'));
  new IntersectionObserver(([entry])=>{
    if(!entry.isIntersecting&&document.pictureInPictureElement!==overviewFilm&&!document.fullscreenElement)overviewFilm.pause();
  }).observe(overviewFilm);
}
function clearAlbum(){
  for(const url of album.values())if(url.startsWith('blob:'))URL.revokeObjectURL(url);
  album=new Map();images.clear();chunks.clear();
}
function source(k,m,i){return 'media/'+k+'/'+m+'-'+i+'.webp'}
// A small group of losslessly packed WebP sheets shares a request.
async function sheetBlob(key){
  const [file,start,length]=sheets[key];
  if(!chunks.has(file)){
    chunks.set(file,fetch(file).then(r=>{
      if(!r.ok)throw Error('Missing frame pack');
      return r.blob();
    }));
  }
  const data=await chunks.get(file);
  if(data.size<start+length)throw Error('Incomplete frame pack');
  return data.slice(start,start+length,'image/webp');
}
function fetchTile(k,m,i){
  const key=source(k,m,i);
  if(images.has(key)){
    const image=images.get(key);images.delete(key);images.set(key,image);return image;
  }
  const img=new Image(),batch=album;
  img.onerror=()=>{
    if(batch!==album)return;
    images.delete(key);playbackError();
  };
  if(batch.has(key)){
    img.src=batch.get(key)||key;
    img.assigned=Promise.resolve();
  }else{
    img.assigned=sheetBlob(key).then(blob=>{
      if(batch!==album)return;
      const url=URL.createObjectURL(blob);
      batch.set(key,url);img.src=url;
      if(!playing)img.addEventListener('load',()=>{if(batch===album)draw()},{once:true});
    }).catch(()=>{if(batch===album)img.onerror()});
  }
  images.set(key,img);
  if(images.size>10)images.delete(images.keys().next().value);
  return img;
}
function playbackError(){
  playing=false;
  el('fact').textContent='A frame failed to load. Select the task again to retry.';
  el('play').setAttribute('aria-label','Play');
  el('play').querySelector('use').setAttribute('href','#i-play');
}
function indexAt(a,t){
  let lo=0,hi=a.length;
  while(lo+1<hi){const mid=(lo+hi)>>1;if(a[mid]<=t)lo=mid;else hi=mid}
  return lo;
}
function snapshot(r,t){
  const end=t>=r.time, step=end?r.steps:indexAt(r.at,t);
  const i=r.spans.findIndex(x=>t<x[1]),ask=i!==-1 && r.spans[i][0]<=t;
  const calls=i<0?r.calls:i+Number(ask);
  const moving=step>0 && (t-r.at[step]<.24) || (step<r.steps && r.at[step+1]-t<.18);
  const state=end?(r.ok?'done':'miss'):ask?'think':moving?'moving':'ready';
  return {state,calls,step,end};
}
function pane(m){
  const r=demo.runs[m],box=document.createElement('div');
  box.className='pane';
  const title=names[m];
  const outcome=demo.supplement?(r.ok?'Solved · ':'Failed · ')+sec(r.time):
    r.ok?sec(r.time):r.steps===demo.budget?'Budget exhausted':'Failed';
  box.innerHTML=`<div class="view ${demo.dojo?'':'square'}"><canvas width="${demo.dojo?640:480}" height="480" aria-label="${title} on ${demo.title}"></canvas>
    <div class="topline">${title}<span class="cert"><i class="dot"></i><span class="state">Starting</span></span></div>
    <div class="bottomline"><span class="clock"></span><span class="live"></span></div></div>
    <div class="summary"><strong>${outcome}</strong><span>${r.steps} steps</span><span>${r.calls} calls</span></div>`;
  el('match').append(box);
  const q=sel=>box.querySelector(sel),ctx=q('canvas').getContext('2d',{alpha:false});
  let shown=-1,old='';
  const id=demo.id;
  const liveNode=q('.live'),clockNode=q('.clock'),stateNode=q('.state');
  return function(t){
    const x=snapshot(r,t),idx=x.step,pg=Math.floor(idx/20);
    if(idx!==shown){
      const img=fetchTile(id,m,pg);
      if(!img.complete && !img.onload)img.onload=()=>{if(id===demo.id&&!playing)draw()};
      if(img.complete && img.naturalWidth){
        const w=img.naturalWidth/5,h=img.naturalHeight/4;
        ctx.drawImage(img,(idx%5)*w,(Math.floor(idx/5)%4)*h,w,h,0,0,ctx.canvas.width,ctx.canvas.height);
        shown=idx;
      }
      const look=Math.min(Math.ceil(rate/3)+1,4);
      for(let j=1;j<=look&&20*(pg+j)<=r.steps;j++)fetchTile(id,m,pg+j);
    }
    const live=compactClock.matches?x.calls+(x.calls===1?' call':' calls'):`${x.step} ${x.step===1?'step':'steps'} · ${x.calls} ${x.calls===1?'call':'calls'}`;
    if(liveNode.textContent!==live)liveNode.textContent=live;
    clockNode.textContent=sec(Math.min(t,r.time));
    if(x.state!==old){
      old=x.state;
      box.className='pane '+old;
      stateNode.textContent=({done:'Success',miss:'Failed',think:'Thinking',moving:'Moving',ready:t>r.at[1]?'Checking':x.calls?'Preparing':'Starting'})[old];
    }
  };
}
function first(){
  const paired=[demo.runs.burst,demo.runs[baseline]];
  const ok=paired.filter(r=>r.ok);
  return Math.min(...(ok.length?ok:paired).map(r=>r.time));
}
function readyAt(next){
  return ['burst',baseline].every(m=>{
    const r=demo.runs[m],img=fetchTile(demo.id,m,Math.floor(indexAt(r.at,next)/20));
    return img.complete && img.naturalWidth;
  });
}
const lengthS=()=>el('mode').value==='lead'?first():Math.max(demo.runs.burst.time,demo.runs[baseline].time);
function draw(){
  for(const paint of panes)paint(time);
  if(el('evidence').open)el('notes').style.setProperty('--when',time/Math.max(demo.runs.burst.time,demo.runs[baseline].time)*100+'%');
  const seek=el('seek'),p=time/lengthS();
  const stops=el('moments').children;
  if(stops.length){
    const phase=Array.from(stops).filter(b=>Number(b.dataset.time)<=time+.00001).at(-1);
    for(const b of stops)if((b===phase)!==(b.getAttribute('aria-pressed')==='true'))b.setAttribute('aria-pressed',String(b===phase));
  }
  seek.value=Math.round(10000*p);
  seek.style.setProperty('--q',p*100+'%');
  seek.setAttribute('aria-valuetext',sec(time)+' of '+sec(lengthS()));
  el('now').textContent=(time===lengthS()?time.toFixed(2):time.toFixed(1))+'s';
}
function tick(t){
  const dt=Math.max(0,Math.min(0.15,(t-prev)/1000));prev=t;
  if(playing&&!document.hidden&&onScreen){
    if(time<lengthS()){
      const next=Math.min(time+dt*rate,lengthS());
      if(!readyAt(next))return requestAnimationFrame(tick);
      time=next;
      if(time>=lengthS())until=t+2600;
    }else if(el('mode').value==='full')play(false);
    else if(!until||t>until){time=0;until=0}
    draw();
  }
  requestAnimationFrame(tick);
}
function play(b){
  if(b&&!overviewFilm.paused){resumeDemo=false;overviewFilm.pause()}
  if(b&&time>=lengthS())time=0;
  playing=b;until=0;prev=performance.now();
  const p=el('play'),action=b?'Pause':'Play';
  p.setAttribute('aria-label',action);p.title=action;p.querySelector('use').setAttribute('href',b?'#i-pause':'#i-play');
  draw();
}
function jump(t){time=cap(t,0,lengthS());play(false);const v=version;setTimeout(()=>{if(v===version&&!playing)draw()},100)}
function setRate(speed){
  rate=speed;
  for(const o of el('rate').options)if(parseFloat(o.textContent)===speed)o.selected=true;
}
function buildRows(cols,rows,cls=''){
  return `<div class="scroll" tabindex="0" role="region" aria-label="Comparison table"><table class="${cls}"><thead><tr>${cols.map(c=>'<th scope="col">'+c+'</th>').join('')}</tr></thead><tbody>${rows.map(([top,...cells])=>'<tr class="'+(top?'top':'')+'">'+cells.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
}
function tracks(){
  const records=['burst',baseline],longest=Math.max(...records.map(k=>demo.runs[k].time));
  return `<div class="tracks"><div class="legend"><b>Full trial · elapsed seconds</b><span>Model request</span><span>Other time</span></div>${records.map(k=>{
    const r=demo.runs[k];
    const segments=r.spans.map(([a,b])=>`<i style="left:${100*a/r.time}%;width:${100*(b-a)/r.time}%"></i>`).join('');
    return `<div class="trackrow"><label for="line-${k}">${names[k]}</label><button id="line-${k}" class="track" aria-label="Seek within the complete ${names[k]} timeline"><span style="width:${100*r.time/longest}%">${segments}</span><em></em></button><b>${sec(r.time)}</b></div>`;
  }).join('')}<p class="small">Select a point on either bar to inspect both runs at that time. A blank segment follows the end of a trial.</p></div>`;
}
el('notes').onclick=e=>{
  const track=e.target.closest('.track'); if(!track)return;
  const r=track.getBoundingClientRect();el('mode').value='full';
  jump((e.detail===0 ? .5 : (e.clientX-r.left)/r.width)*lengthS());focusDemo();
};
function controlRoute(){
  if(demo.id==='coin')return 'The RGB skill deferred before the first action. Both agents used the language model. The time difference includes the effects of DFlash2 and prefix caching.';
  if(demo.id==='d00')return 'Instant-RUA deferred to the model before moving.';
  if(demo.runs.burst.calls>0){

    const r=demo.runs.burst,steps=indexAt(r.at,r.spans[0][0]);
    return steps?'The first model request came after '+steps+' robot steps. The remaining action budget carried over.':'The controller requested help before the first recorded action.';
  }
  if(['011','006','023','027','035'].includes(demo.id))return 'A stored program was aligned to the current scene and executed without a model request.';
  return 'A geometric skill completed this task without a language model request.';
}
function describe(){
  const a=demo.runs.burst,b=demo.runs[baseline],both=a.ok&&b.ok,win=b.time>a.time;
  const label=names[baseline];
  const missing=!a.ok&&!b.ok;
  el('mode').options[0].textContent=missing?'First stop':'First finish';
  el('goto').textContent=missing?'First stop':'First finish';
  const marks=el('moments');
  marks.dataset.task=demo.id;
  marks.hidden=!demo.cues?.length;
  marks.replaceChildren();
  for(const [step,caption] of demo.cues||[]){
    const t=caption==='Model takes over'?a.spans[0][0]:step===a.steps?a.time:a.at[step];
    const btn=document.createElement('button');
    btn.type='button';btn.dataset.time=t;btn.setAttribute('aria-pressed','false');
    btn.innerHTML=`<img alt="" src="${previews[`media/${demo.id}/cue-${step}.webp`]}"><span>${caption}<small>${sec(t)}</small></span>`;
    btn.onclick=()=>{if(t>lengthS())el('mode').value='full';jump(t);focusDemo()};
    marks.append(btn);
  }
  el('task').textContent=demo.title;el('task').title=demo.task;el('match').setAttribute('aria-label',demo.task);
  el('context').textContent=demo.suite+(demo.fresh?' · Supplement':demo.dojo?' · Pilot':'');
  el('timing').textContent=demo.supplement?'We verified the initial robot state and all three camera views. Each action has a recorded timestamp. These selected trials use task-specific RGB skills and stay separate from the paper results.':demo.fresh?'We logged a timestamp after each action. The new runs shared a GPU with other workloads and are excluded from the paper results. The initial joint states and three camera views passed the alignment checks.':'Frames within each motion follow estimated step times from the execution log.';
  el('score').innerHTML=both?`<span>${demo.dojo?'Control':'Wall time'} · ${sec(a.time)} vs. ${sec(b.time)}</span><b>${win?mult(b.time/a.time)+' faster':num((a.time/b.time-1)*100,1)+'% slower'}</b>`:missing?'<b>Both failed</b>':'<b>Success vs. failure</b>';
  if(demo.supplement&&!both)el('score').innerHTML='<b>'+a.calls+' vs. '+b.calls+' calls</b>';
  const other=snapshot(b,a.time);
  let text;
  if(missing)text='Neither controller finished. No speedup is reported.';
  else if(!a.ok)text=`Only ${label} finished this task.`;
  else if(both&&!win)text=`${label} finished ${sec(a.time-b.time)} earlier.`;
  else if(!other.step)text=`<b>Instant-RUA finished</b> before ${label} moved.`;
  else text=`When <b>Instant-RUA finished</b>, ${label} had taken ${other.step} of ${b.steps} steps.`;
  el('fact').innerHTML=text;el('move').hidden=!b.steps;
  const cols=['Controller','Outcome',demo.dojo?'Control':'Wall time',...(demo.dojo?['With reset & recording']:[]),'Model requests','Steps','Calls'];
  const rows=['burst',baseline].map(m=>{
    const r=demo.runs[m];return [m==='burst',names[m],r.ok?'Success':'Failed',sec(r.time),...(demo.dojo?[sec(r.total)]:[]),sec(r.request),r.steps,r.calls];
  });
  el('notes').innerHTML=`<p><b>${demo.suite} · ${demo.info} · ${demo.budget}-step budget</b></p><p>“${demo.task}”</p>${demo.goal?'<p>'+demo.goal+'</p>':''}<p>${controlRoute()}</p>${buildRows(cols,rows)}${tracks()}`;
  const why=demo.dojo?`${demo.fresh?'Additional RoboDojo trial':'RoboDojo pilot'} on an NVIDIA L20C. The shared clock starts after reset and includes perception, inference and execution. ${both?'Including reset and recording, the baseline-to-Instant time ratio is '+mult(b.total/a.total)+'. ':''}Both agents see the same layout. The renderer introduces small pixel differences.`:
    demo.suite==='RoboCasa365'?'RoboCasa365 extension on an NVIDIA L20C. Wall time includes opening the environment. This replay uses the right camera and verifies the recorded actions against the same starting images and environment success.':
    `Unpaced simulation on ZW810E hardware. The clock follows the measured episode wall time, including model waits. The video replays each recorded action in the simulator. Initial camera images, recorded actions and steps to success were checked. Replaying on another CPU can introduce small numerical differences.${['rehearse','datumrl'].includes(baseline)?' This comparison uses the published 4B baseline configuration against the 27B-backed Instant-RUA.':''}`;
  const view=demo.id==='k039'?why.replace('the right camera','the left camera with a wrist inset'):why;
  const omitted=demo.id==='035'?' The Fast-RUA★ replay did not reproduce the recorded outcome on this CPU and is omitted.':'';
  el('provenance').textContent=view+omitted+(demo.supplement?' Fast-RUA uses autoregressive decoding. Instant-RUA uses DFlash2 and prefix caching when it calls the same Fast-RUA-27B-RL model. Both receive the same text instruction without a video.':' Fast-RUA uses autoregressive decoding. Fast-RUA★ uses DFlash2 and prefix caching. Both use the same Fast-RUA-27B-RL weights. No agent receives a demonstration video.');
}
function loadDemo(id,m,autoplay=true){
  version++;const v=version;clearAlbum();
  demo=byID(id)||demos[0];baseline=demo.runs[m]&&m!=='burst'?m:'native';
  time=0;playing=false;until=0;setRate(demo.speed);el('mode').value='lead';
  el('match').replaceChildren();
  panes=['burst',baseline].map(pane);describe();
  el('methods').innerHTML='<span>Compare with</span>'+['native','dflash','rehearse','datumrl'].filter(k=>demo.runs[k]).map(k=>`<button data-method="${k}" aria-pressed="${k===baseline}">${names[k]}</button>`).join('');
  if(demo.fresh){
    const a=demo.runs.burst,b=demo.runs.native;
    const note=a.ok&&b.ok?' · '+mult(b.total/a.total)+' including reset and recording':' · Outcome comparison only';
    el('methods').textContent='Additional trial'+note;
  }
  document.querySelectorAll('.item').forEach(item=>item.setAttribute('aria-pressed',String(item.dataset.task===demo.id)));
  if(demo.supplement){
    el('methods').textContent=demo.id==='coin'?'Model from step 0 · Includes decoding and cache gains':
      demo.id==='realign'?'RGB skill · Model took over after 71 steps':'Task-specific RGB skill';
    if(demo.id==='coin'||demo.id==='buttons'){
      const shortcut=document.createElement('button');
      shortcut.className='variant';
      shortcut.textContent=demo.id==='coin'?'Wrist view · Development run':'Watch both zero-call runs';
      shortcut.onclick=()=>openFilm(demo.id==='coin'?'coin-closeup':'dojo');
      el('methods').append(shortcut);
    }
  }
  const variants={
    'ruler':['realign','Layout with recovery'],
    'realign':['ruler','Zero-call layout'],
    '007':['p007','Try the object change'],'p007':['007','See the original objects'],
    'n000':['n010','See the failed layout'],'n010':['n000','See the successful layout'],
    'k009':['k039','See model recovery'],'k039':['k009','See a direct press'],
    'd06':['d08','Change the color order'],'d08':['d06','Change the color order'],
    'd03':['n000','See a zero-call run']
  };
  const variant=variants[demo.id];
  if(variant&&byID(variant[0])){
    const button=document.createElement('button');
    button.className='variant';button.textContent=variant[1];
    button.onclick=()=>{
      const alt=byID(variant[0]);
      hardOnly=!!alt.challenge;el('filter').value='';populate();
      loadDemo(alt.id,baseline);alignChoice();focusDemo();
    };
    el('methods').append(button);
  }
  if(location.protocol.startsWith('http')){
    const url=new URL(location.href);
    url.searchParams.set('demo',demo.id);
    if(hardOnly)url.searchParams.set('set','hard');else url.searchParams.delete('set');
    if(baseline!=='native')url.searchParams.set('vs',baseline);else url.searchParams.delete('vs');
    history.replaceState(null,'',url);
  }
  const start=['burst',baseline].map(async k=>{
    const img=fetchTile(demo.id,k,0);
    await img.assigned;
    if(v===version)await img.decode();
  });
  play(false);
  Promise.all(start).then(()=>{
    if(v!==version||time!==0||el('reel').open)return;
    if(overviewFilm.paused)play(autoplay);
    else {draw();resumeDemo=autoplay}
  }).catch(()=>{if(v===version)el('fact').textContent='The recording could not be loaded. Check that the media folder is next to this page.'});
}
function populate(){
  const list=demos.filter(d=>!hardOnly||d.challenge);
  el('hardTasks').setAttribute('aria-pressed',String(hardOnly));
  el('allTasks').setAttribute('aria-pressed',String(!hardOnly));
  el('hardTasks').textContent='Harder tasks · '+demos.filter(d=>d.challenge).length;
  el('allTasks').textContent='All · '+demos.length;
  const suite=el('filter').value;
  el('filter').options.length=1;
  for(const label of new Set(list.map(d=>d.suite)))el('filter').add(new Option(label,label));
  el('filter').value=list.some(d=>d.suite===suite)?suite:'';
  el('choices').innerHTML=list.filter(d=>!el('filter').value||d.suite===el('filter').value).map(d=>
    `<button class="item" aria-pressed="${demo?.id===d.id}" data-task="${d.id}"><img src="${previews[`media/${d.id}/thumb.webp`]}" loading="lazy" alt=""><span><strong>${d.title}</strong><small>${d.suite}${d.runs.burst.ok?'':' · Both failed'}</small></span></button>`).join('');
  el('choices').scrollTop=0;el('choices').scrollLeft=0;
}
function switchCollection(hard){
  hardOnly=hard;
  el('filter').value='';
  populate();
  if(hardOnly&&!demo.challenge)loadDemo(el('choices').firstElementChild.dataset.task,'native');
  else{
    const url=new URL(location.href);
    if(hardOnly)url.searchParams.set('set','hard');else url.searchParams.delete('set');
    if(location.protocol.startsWith('http'))history.replaceState(null,'',url);
    alignChoice();
  }
}
el('hardTasks').onclick=()=>switchCollection(true);
el('allTasks').onclick=()=>switchCollection(false);
el('filter').onchange=()=>{populate();if(el('filter').value && el('filter').value!==demo.suite)loadDemo(el('choices').firstElementChild.dataset.task,baseline)};
el('choices').onclick=e=>{const btn=e.target.closest('button');if(btn){loadDemo(btn.dataset.task,baseline);focusDemo()}};
el('methods').onclick=e=>{if(e.target.dataset.method){loadDemo(demo.id,e.target.dataset.method);focusDemo()}};
el('play').onclick=()=>play(!playing);
el('reset').onclick=()=>{time=0;play(true)};
el('seek').oninput=e=>jump(+e.target.value/10000*lengthS());
el('mode').onchange=()=>{if(el('mode').value==='lead'){time=0;setRate(demo.speed)}play(true)};
el('rate').onchange=e=>{setRate(parseFloat(e.target.selectedOptions[0].textContent));play(true)};
el('goto').onclick=()=>{jump(first());focusDemo()};
function focusDemo(){
  if(el('match').getBoundingClientRect().top<document.querySelector('header').offsetHeight || document.querySelector('.transport').getBoundingClientRect().bottom>innerHeight)el('cinema').scrollIntoView({block:'start'});
}
el('move').onclick=()=>{
  el('mode').value='full';
  time=Math.max(0,demo.runs[baseline].at[1]-.32);
  setRate(demo.dojo?2:1);play(true);focusDemo();
};
el('expand').onclick=()=>{
  const isBig=el('cinema').classList.toggle('big');
  el('expand').title=isBig?'Exit expanded view':'Expand player';
  el('expand').setAttribute('aria-label',el('expand').title);
};
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&el('cinema').classList.contains('big'))el('expand').click();
  if(e.code==='Space'&&e.target===document.body&&el('match').getBoundingClientRect().bottom>50&&el('match').getBoundingClientRect().top<innerHeight){e.preventDefault();play(!playing)}
});
document.addEventListener('visibilitychange',()=>prev=performance.now());
let resume=false;
const filmNotes={
  dojo:'Instant-RUA finishes the ruler task before Fast-RUA moves. Both comparisons play at 4× and stop at the first success.',
  'coin-closeup':'Development run only. The front and wrist cameras show the same zero-call deposit at 3×. This is a different layout from the paired test.',
  'dojo-full':'All four paired trials, including the endings. Both sides share a clock. Playback speeds up during long waits and the current rate appears at the top right.',
  harder:'Both sides run at the same speed. Each clip runs through the first success.',
  comparison:'Both sides run at the same speed. Each clip runs through the first success.'
};
function filmAddress(f){
  if(!location.protocol.startsWith('http'))return;
  const url=new URL(location.href);
  if(f)url.searchParams.set('film',f);else url.searchParams.delete('film');
  history.replaceState(null,'',url);
}
function openFilm(f){
  const button=Array.from(el('films').children).find(b=>b.dataset.film===f);
  if(!button)return;
  if(!el('reel').open){
    resume=playing||resumeDemo;overviewFilm.pause();play(false);el('reel').showModal();
  }
  for(const b of el('films').children)b.setAttribute('aria-pressed',String(b===button));
  const src='assets/'+f+'.mp4';
  el('filmNote').textContent=filmNotes[f];
  el('film').setAttribute('aria-label',button.textContent);
  el('film').src=src;
  el('saveFilm').href=src;el('saveFilm').download='Instant-RUA-'+f+'.mp4';
  filmAddress(f);
  el('film').play().catch(()=>{});
}
el('films').onclick=e=>{if(e.target.dataset.film)openFilm(e.target.dataset.film)};
el('openReel').onclick=()=>openFilm('dojo');
el('reel').onclose=()=>{
  el('film').pause();filmAddress(null);if(resume)play(true);
};
el('closeReel').onclick=()=>el('reel').close();
el('reel').onclick=e=>{if(e.target===el('reel'))el('reel').close()};
el('evidence').ontoggle=()=>draw();

const copyBib=el('copyBib');
let copyTimer;
copyBib.hidden=false;
copyBib.onclick=async()=>{
  const code=el('bibtex'),label=copyBib.querySelector('span');
  try{
    await navigator.clipboard.writeText(code.textContent);
    label.textContent='Copied';
  }catch{
    const range=document.createRange();
    range.selectNodeContents(code);
    const selection=window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    label.textContent='Selected · Copy manually';
  }
  clearTimeout(copyTimer);
  copyTimer=setTimeout(()=>{label.textContent='Copy BibTeX'},3000);
};
function selectFromAddress(){
  const params=new URLSearchParams(location.search);
  const chosen=byID(params.get('demo'));
  hardOnly=chosen?(params.get('set')==='hard' && !!chosen.challenge):true;
  populate();
  loadDemo(chosen?.id,params.get('vs'),!reduced);
  alignChoice();
  if(params.has('film')){
    openFilm(params.get('film'));
    resume=!reduced;
  }
}
function alignChoice(){
  const active=el('choices').querySelector('[aria-pressed=true]');
  if(active){const a=active.getBoundingClientRect(),b=el('choices').getBoundingClientRect();el('choices').scrollTop=a.top-b.top;el('choices').scrollLeft=a.left-b.left}
}
// Keep the current section visible in the left index as the user scrolls.
const sectionNav=el('sectionNav'),navToggle=el('navToggle');
const sections=Array.from(sectionNav.querySelectorAll('.sections a'),link=>({
  link, target:document.querySelector(link.hash)
}));
function markSection(){
  const atEnd=scrollY+innerHeight>=document.documentElement.scrollHeight-2;
  const top=document.querySelector('header').offsetHeight;
  const cutoff=top+innerHeight*.25;
  // On tall screens Team and Citation can share the last scroll position.
  const selected=atEnd&&sections.find(s=>s.link.hash===location.hash&&s.target.getBoundingClientRect().top>=top-1);
  const current=selected||(atEnd?sections.at(-1):sections.filter(s=>s.target.getBoundingClientRect().top<=cutoff).pop()||sections[0]);
  if(current.link.hasAttribute('aria-current'))return;
  for(const {link} of sections)link.removeAttribute('aria-current');
  current.link.setAttribute('aria-current','location');
}
function menu(open){
  navToggle.setAttribute('aria-expanded',String(open));
}
navToggle.onclick=()=>menu(navToggle.getAttribute('aria-expanded')!=='true');
sectionNav.addEventListener('click',event=>{
  if(event.target.closest('a,button'))menu(false);
});
function dismissNav(event){
  if(navToggle.getAttribute('aria-expanded')==='true'&&!event.target.closest('#navToggle,#sectionNav'))menu(false);
}
document.addEventListener('click',dismissNav);
document.addEventListener('focusin',dismissNav);
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&navToggle.getAttribute('aria-expanded')==='true'){
    menu(false);navToggle.focus();
  }
});
window.addEventListener('scroll',markSection,{passive:true});
window.addEventListener('resize',markSection);
window.addEventListener('hashchange',markSection);
new ResizeObserver(markSection).observe(document.querySelector('main'));
selectFromAddress();
requestAnimationFrame(tick);
