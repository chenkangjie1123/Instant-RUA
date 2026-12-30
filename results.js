'use strict';

const pct=(x,n)=>num(x/n*100,1)+'%';
const star='Fast-RUA★ adds DFlash2 and prefix caching to Fast-RUA. Instant-RUA uses the same 27B service for model calls.';
const bar=(v,max)=>`<span class="meter"><i style="width:${v/max*100}%"></i></span>${num(v)}`;
const studySelect=el('studySelect');
for(const button of el('study').querySelectorAll('button')){
  studySelect.add(new Option(button.textContent,button.dataset.id));
}
studySelect.onchange=()=>results(studySelect.value);
function results(key){
  const container=el('resultsPanel');
  const tab=key==='native'?'dflash':key;
  studySelect.value=tab;
  el('study').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.id===tab));
  let title,summary,grid,note,toggle='';
  if(tab==='dflash'){
    const all=stats[key],pool=all.at(-1),o=pool.measures.burst,r=pool.measures[key];
    title=mult(r[1]/o[1])+' faster than '+names[key];
    toggle=`<div class="toggle" role="group" aria-label="Six-suite reference"><button data-id="dflash" aria-pressed="${key==='dflash'}">Fast-RUA★</button><button data-id="native" aria-pressed="${key==='native'}">Fast-RUA</button></div>`;
    summary=`Success rose from <strong>${pct(r[0],pool.n)} to ${pct(o[0],pool.n)}</strong> over ${pool.n} trials. Mean model calls fell from ${num(r[3])} to ${num(o[3])} on ${pool.both} shared successes.`;
    grid=buildRows(['Suite','Starts','Solved, baseline → ours','Shared','Time (s)','Steps','Calls','Speedup'],all.map(g=>{
      const b=g.measures[key],a=g.measures.burst;
      return [g.name==='Pooled',g.name,g.n,b[0]+' → '+a[0],g.both,...[1,2,3].map(i=>{const d=i===2?1:2;return num(b[i],d)+' → '+num(a[i],d)}),mult(b[1]/a[1])];
    }));
    note=`Each pair lists ${names[key]} first and the prepared controller second. Counting all attempt time, including failures, seconds per success fell from ${num(r[4])} to ${num(o[4])} (${mult(r[4]/o[4])}). The prepared library took 9.39 worker-hours to collect, charged separately. ${star}`;
  }else if(tab==='field'){
    title='Ten agents on LIBERO';
    summary='Instant-RUA ran <strong>2.70× to 32.14× faster</strong> on the 43 of 80 starts all ten agents solved.';
    const scores=stats.field.measures,ranked=Object.entries(scores).sort((x,y)=>x[1][1]-y[1][1]);
    grid=buildRows(['Method','Solved','Success','Mean time (s)','Steps','Calls','All s / solve','Speedup vs. method'],ranked.map(([id,a])=>[id==='instant',names[id],a[0]+'/80',num(a[0]/.8)+'%',bar(a[1],ranked.at(-1)[1][1]),num(a[2],1),num(a[3]),num(a[4]),id==='instant'?'—':mult(a[1]/scores.instant[1])]));
    note='Mean time, steps and calls use common successes. All seconds per solve includes failed attempts. Models, tools and decoding differ across methods. These methods were compared on the same task instances, with their own execution interfaces.';
  }else if(tab==='visits'){
    title='Starting with an empty library';
    summary='Including first visits, Instant-RUA ran <strong>3.70× faster</strong> than Fast-RUA★ and <strong>7.21× faster</strong> than Fast-RUA. It solved 137 of 144 trials against 138 for each baseline.';
    grid=buildRows(['Visits included','Shared','Fast-RUA (s)','Fast-RUA★ (s)','Online (s)','Online calls','vs. Fast-RUA','vs. Fast-RUA★'],stats.visits.map(g=>{
      const b=g.measures.native,a=g.measures.online,s=g.measures.dflash;
      return [g.name==='6',g.name==='1'?'First visit':'1 – '+g.name,g.both,num(b[1]),num(s[1]),num(a[1]),num(a[3]),mult(b[1]/a[1]),mult(s[1]/a[1])];
    }));
    note='We tested 24 task variants over six visits each. Each row includes all earlier visits. Timing includes memory access and uses three-way shared successes. On all six visits, mean action counts were 140.42 for Fast-RUA, 140.48 for Fast-RUA★ and 140.53 online. This separate LIBERO and LIBERO-PRO study disabled geometric skills and the trained selector.';
  }else if(tab==='casa'){
    title='Three tasks in simulated kitchens';
    summary='Instant-RUA solved <strong>31 of 72</strong> trials, including 28 without a model call. Fast-RUA solved 9 and Fast-RUA★ solved 7.';
    grid=buildRows(['Reference','Starts','Solved, baseline → ours','Shared','Time (s)','Steps','Calls','Speedup'],stats.casa.map(g=>{
      const b=g.measures[g.name],a=g.measures.burst;
      return [false,names[g.name],g.n,b[0]+' → '+a[0],g.both,...[1,2,3].map(i=>num(b[i])+' → '+num(a[i])),mult(b[1]/a[1])];
    }));
    note='This separate L20C evaluation covers the microwave, faucet and drawer. Only four starts were solved by both Fast-RUA and Instant-RUA. The starred comparison shares three successes, so the two speedups describe different small sets.';
  }else{
    title='Two arms in Isaac Sim';
    summary='All three agents solved all six block layouts. Instant-RUA ran <strong>4.72× faster</strong> than Fast-RUA during control and <strong>3.91× faster</strong> including reset and recording.';
    grid=buildRows(['Method','Blocks solved','Control (s)','Total (s)','Steps','Calls','Bowls solved'],[
      [false,'Fast-RUA','6 / 6','211.50','226.25','202.2','12.67','1 / 3'],
      [false,'Fast-RUA★','6 / 6','77.92','92.28','212.2','12.50','0 / 3'],
      [true,'Instant-RUA','6 / 6','44.78','57.81','179.2','2.17','2 / 3']]);
    note='Time, steps and calls cover the block trials. Instant-RUA solved five without a model call. The agents did not share any bowl successes, so bowl speedup is undefined. The pilot uses an L20C and stays separate from the six-suite study on ZW810E accelerators.';
  }
  let extra='';
  if(tab==='dojo' && DATA.recap.length){
    const comparison=DATA.recap.map(d=>{
      const x=d.runs.native,y=d.runs.burst;
      const rate=d.eligible?mult(x.seconds/y.seconds):'—';
      const rowName=(d.task==='stack_bowls'?'Bowls':'Blocks')+' · '+d.seed+' / '+d.layout;
      const name=byID(d.id)?`<button class="rowlink" data-jump="${d.id}">${rowName}</button>`:rowName;
      const pair=(i,j)=>i+' → '+j;
      const outcome=r=>r.success?'Solved':'Failed';
      return [false,name,pair(outcome(x),outcome(y)),pair(num(x.seconds),num(y.seconds)),pair(num(x.total),num(y.total)),pair(x.steps,y.steps),pair(x.calls,y.calls),rate,d.eligible?mult(x.total/y.total):'—'];
    });
    const blocks=DATA.recap.filter(r=>r.task==='stack_blocks_by_language'&&r.eligible);
    if(blocks.length===4){
      const mean=(m,key)=>blocks.reduce((t,r)=>t+r.runs[m][key],0)/blocks.length;
      const pair=key=>num(mean('native',key))+' → '+num(mean('burst',key));
      const ratio=key=>mult(mean('native',key)/mean('burst',key));
      comparison.push([true,'Block mean','4/4 → 4/4',pair('seconds'),pair('total'),pair('steps'),pair('calls'),ratio('seconds'),ratio('total')]);
    }
    extra=`<div class="row newheading"><h3>Stacking on additional layouts</h3></div><p>Fast-RUA → Instant-RUA on a shared accelerator. These additional trials are separate from the paper. Block ratios use all four layouts.</p>${buildRows(['Task · seed / layout','Outcome','Control (s)','Total (s)','Steps','Calls','Control ratio','Total ratio'],comparison)}<p class="fine">Total time includes reset and recording. A dash marks trials without a shared success on aligned views. No agent receives video input.</p>`;
  }
  if(tab==='dojo' && typeof skillDemos!=='undefined'){
    const rows=skillDemos.map(d=>{
      const x=d.runs.native,y=d.runs.burst;
      const pair=k=>num(x[k])+' → '+num(y[k]);
      const solved=r=>r.ok?'Solved':'Failed';
      const ratio=k=>x.ok&&y.ok?mult(x[k]/y[k]):'—';
      const name='<button class="rowlink" data-jump="'+d.id+'">'+d.title+'</button>';
      return [false,name,solved(x)+' → '+solved(y),pair('time'),pair('total'),x.steps+' → '+y.steps,x.calls+' → '+y.calls,ratio('time'),ratio('total')];
    });
    extra='<div class="row newheading"><h3>Tool use, counting and precision</h3></div>'+
      '<p>Fast-RUA → Instant-RUA with task-specific RGB skills. These four matched trials are separate from the paper and pilot.</p>'+
      buildRows(['Replay','Outcome','Control (s)','Total (s)','Steps','Calls','Control ratio','Total ratio'],rows)+
      '<p class="fine">Both agents succeeded only on the coin trial. Its speedup includes DFlash2 and prefix caching. Total time includes reset and recording. The wrist view shows a separate development run.</p>'+
      '<div class="studyLinks"><button class="rowlink" data-film="dojo-full">Watch all four comparisons</button><button class="rowlink" data-film="coin-closeup">Coin close-up · Development run</button><a class="rowlink" href="assets/robodojo-trials.csv" download>Download trial data</a></div>'+extra;
  }
  container.innerHTML=`<div class="row"><h3>${title}</h3>${toggle}</div><p>${summary}</p>${grid}<details class="studyNotes"><summary>Evaluation details</summary><p>${note}</p></details>${extra}`;
}
for(const id of ['study','resultsPanel'])el(id).onclick=e=>{if(e.target.dataset.id)results(e.target.dataset.id);
  if(e.target.dataset.film)openFilm(e.target.dataset.film);
  if(e.target.dataset.jump){
    hardOnly=false;el('filter').value='';populate();loadDemo(e.target.dataset.jump,'native');el('cinema').scrollIntoView({block:'start'});
    const active=el('choices').querySelector('[aria-pressed=true]');
    if(active)active.scrollIntoView({block:'nearest',inline:'nearest'});
  }};
results('dflash');
