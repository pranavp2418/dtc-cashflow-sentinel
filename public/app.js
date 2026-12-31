"use strict";
const $=id=>document.getElementById(id), money=(n,dec=0)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',minimumFractionDigits:dec,maximumFractionDigits:dec}).format(n);
let report=null,fallback=null,tab='overview',log=[],currentDecision=null,loadSeq=0;
const pageTitles={overview:'Treasury command center',forecast:'13-week cash forecast',ap:'Accounts payable triage',treasury:'Treasury yield optimizer',evaluation:'Evaluation & evidence',data:'Data & assumptions'};
const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tone=action=>action==='QUARANTINE'?'bad':action==='REVIEW'||action==='PENDING'?'warn':action==='EARLY DISCOUNT'||action==='PASS'?'good':'';
const tag=(label,kind='')=>`<span class="tag ${kind}">${escape(label)}</span>`;
const number=(n)=>`<span class="${n<0?'amount-negative':''}">${money(n)}</span>`;
function status(label,kind=''){ $('status').textContent=label;$('status').className='tag '+kind; }
function showTab(id){tab=id; document.querySelectorAll('.view').forEach(x=>x.classList.toggle('hidden',x.id!=='view-'+id));document.querySelectorAll('.nav').forEach(x=>x.classList.toggle('active',x.dataset.tab===id));$('pageTitle').textContent=pageTitles[id];window.scrollTo({top:0,behavior:'smooth'});}
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',()=>showTab(b.dataset.tab)));
document.querySelectorAll('[data-jump]').forEach(b=>b.addEventListener('click',()=>showTab(b.dataset.jump)));
function kpi(label,value,sub,icon,t=''){return `<div class="kpi"><div class="kpi-label">${escape(label)} <span class="kpi-icon">${icon}</span></div><strong class="${t}">${escape(value)}</strong><small>${escape(sub)}</small></div>`;}
function chart(container,weekly,withSweep=false){
 const W=760,H=267,L=58,R=16,T=19,B=31,CW=W-L-R,CH=H-T-B;
 let series=withSweep?[['closing','#177c68',false],['checkingAfterSweep','#354c5f',false],['floor','#d57928',true]]:[['closing','#177c68',false],['minCash','#354c5f',false],['floor','#d57928',true]];
 let values=weekly.flatMap(w=>series.map(s=>w[s[0]]));
 let ymax=Math.ceil(Math.max(...values,0)/50000)*50000||50000,ymin=Math.min(0,Math.floor(Math.min(...values)/50000)*50000);
 const y=v=>T+CH*(ymax-v)/(ymax-ymin),x=i=>L+CW*i/12;
 const f=v=>v===0?'$0':'$'+Math.round(v/1000)+'k';
 let grid='';for(let i=0;i<5;i++){const v=ymin+(ymax-ymin)*i/4,g=y(v);grid+=`<line x1="${L}" y1="${g}" x2="${W-R}" y2="${g}" stroke="#e1ebe5"/><text x="${L-9}" y="${g+4}" text-anchor="end" font-size="11" fill="#6b7b76">${f(v)}</text>`;}
 let labels=weekly.map((v,i)=>`<text x="${x(i)}" y="${H-10}" text-anchor="middle" font-size="11" fill="#657671">W${v.week}</text>`).join('');
 let lines=series.map(([key,color,dash],j)=>{
 const pts=weekly.map((v,i)=>`${x(i)},${y(v[key])}`).join(' ');
 const area=j===0?`<polygon points="${x(0)},${y(ymin)} ${pts} ${x(12)},${y(ymin)}" fill="#dff1e7" opacity=".72"/>`:'';
 const circles=weekly.map((v,i)=>`<circle cx="${x(i)}" cy="${y(v[key])}" r="3" fill="${color}"><title>Week ${v.week} · ${key}: ${money(v[key])}</title></circle>`).join('');
 return area+`<polyline points="${pts}" fill="none" stroke="${color}" stroke-width="${j===0?3:2}" ${dash?'stroke-dasharray="6 5"':''} stroke-linecap="round" stroke-linejoin="round"/>`+circles;
 }).join('');
 $(container).innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Line chart of 13-week cash and liquidity reserve">${grid}${lines}${labels}</svg>`;
}
function render(){let r=report,m=r.metrics; $('scenarioDesc').textContent=r.description;$('navCount').textContent=m.reviewCount;
 $('kpis').innerHTML=kpi('Opening bank cash',money(m.openingCash),'Operating checking · as of Jan 4','▣')+kpi('Minimum liquidity cushion',money(m.minHeadroom),`Week ${m.minWeek} · above/(below) floor`,'↘',m.minHeadroom<0?'negative':'positive')+kpi('Recommended treasury sweep',money(m.sweep),`Estimated 30-day yield ${money(m.yield30,2)}`,'◇',m.sweep?'positive':'')+kpi('AP exceptions',String(m.reviewCount),`${money(m.duplicateAmount)} suspected duplicate value`,'◫');
 $('forecastTag').outerHTML='<span id="forecastTag" class="tag '+(m.shortfall?'bad':'good')+'">'+(m.shortfall?'Liquidity breach':'Reserve maintained')+'</span>';
 $('chartFooter').innerHTML=`<span>Ending cash <b>${money(m.endingCash)}</b></span><span>14-day minimum reserve <b>${money(m.reserve)}</b></span>`;
 chart('chart',r.weekly);chart('forecastChart',r.weekly);chart('treasuryChart',r.weekly,true);
 $('summary').innerHTML=r.summary.map((s,i)=>`<div class="insight"><span class="insight-icon ${i===0&&m.shortfall?'risk':''}">${['↘','!','◇'][i]}</span><div><h3>${['Liquidity position','Payment exceptions','Treasury proposal'][i]}</h3><p>${escape(s)}</p></div></div>`).join('');
 $('priority').innerHTML=r.invoices.slice(0,4).map(v=>`<div class="priority-row">${tag(v.action,tone(v.action))}<div><strong>${escape(v.vendor)}</strong><small>${escape(v.ref)} · ${escape(v.dueDate)}</small></div><span class="amount">${money(v.amount)}</span></div>`).join('');
 $('forecastTable').innerHTML='<thead><tr>'+['Week','Start','Opening','Shopify net','Wholesale AR','Operating costs','AP payments','Closing','Daily low','Reserve cushion'].map((x,i)=>`<th class="${i>1?'num':''}">${x}</th>`).join('')+'</tr></thead><tbody>'+r.weekly.map(w=>`<tr><td><strong>W${w.week}</strong></td><td>${w.start}</td>${['opening','shopify','ar','opex','ap','closing','minCash','minHeadroom'].map(x=>`<td class="num">${number(w[x])}</td>`).join('')}</tr>`).join('')+'</tbody>';
 $('apKpis').innerHTML=kpi('Booked AP',money(m.bookedAP),'Invoice issued as of model start','◫')+kpi('Future AP commitments',money(m.futureAP),'Scheduled supplier liabilities','⌛')+kpi('Potential duplicate',money(m.duplicateAmount),'Quarantined from forecast','!','negative')+kpi('Early payment savings',money(m.discountSavings),'Approved only after policy check','✓','positive');
 renderInvoices();
 $('treasuryPolicy').innerHTML=`<b>Policy result</b><p>${m.shortfall?'Liquidity breach prevents any allocation.':'The allocation uses the narrowest daily surplus throughout the forecast.'}</p><p>Minimum cushion: ${money(m.minHeadroom)} · Additional buffer: ${money(m.contingency)}</p>`;
 $('sweepTag').outerHTML='<span id="sweepTag" class="tag '+(m.sweep?'good':'warn')+'">'+(m.sweep?'Review required':'No safe sweep')+'</span>';
 let pct=m.openingCash?100*m.sweep/m.openingCash:0;
 $('allocation').innerHTML=`<p>Proposed liquid treasury allocation</p><div class="allocation-number">${money(m.sweep)}</div><div class="alloc-bar"><span style="width:${Math.max(0,Math.min(100,pct))}%"></span></div><div class="chart-legend"><span>● Treasury allocation</span><span>Remaining operating checking</span></div><div class="alloc-row"><span>Checking after allocation</span><b>${money(m.openingCash-m.sweep)}</b></div><div class="alloc-row"><span>Hypothetical APY</span><b>${m.apy}%</b></div><div class="alloc-row"><span>Estimated accrued yield (30 days)</span><b>${money(m.yield30,2)}</b></div><div class="alloc-row"><span>Estimated accrued yield (91 days)</span><b>${money(m.yield91,2)}</b></div><div class="alloc-row"><span>Minimum forecast cushion after sweep</span><b class="${m.minHeadroom-m.sweep<0?'amount-negative':''}">${money(m.minHeadroom-m.sweep)}</b></div>`;
 $('approveSweep').disabled=m.sweep===0;
 $('evalScore').textContent=`${r.evaluations.passed}/${r.evaluations.total} passed`;$('evalScore').className='tag '+(r.evaluations.passed===r.evaluations.total?'good':'bad');
 $('tests').innerHTML=r.evaluations.cases.map(c=>`<div class="test-row"><span class="test-circle ${c.pass?'':'fail'}">${c.pass?'✓':'×'}</span><div><b>${escape(c.name)}</b><small>${escape(c.detail)}</small></div></div>`).join('');
 $('audit').innerHTML=r.audit.map(c=>`<div class="audit-row"><div><b>${escape(c.stage)}</b><small>${escape(c.evidence)}</small></div>${tag(c.result,tone(c.result))}</div>`).join('');
 $('sources').innerHTML=[['Bank feed',r.bank.account+' · '+money(r.bank.openingCash)],['Shopify settlement schedule',money(m.shopify)+' expected net receipts within horizon'],['Wholesale receivable schedule',money(m.ar)+' expected receipts (not booked balance)'],['Accounts payable aging',r.invoices.length+' total invoice records including one simulated duplicate. Booked AP '+money(m.bookedAP)],['Settlement timing','Net settlement scenario: '+r.scenarioName]].map(x=>`<div class="source-row"><strong>${escape(x[0])}</strong><p>${escape(x[1])}</p></div>`).join('');
 $('assumptions').innerHTML=Object.entries(r.assumptions).map(([k,v])=>`<div class="assumption-row"><strong>${escape(k[0].toUpperCase()+k.slice(1))}</strong><p>${escape(v)}</p></div>`).join('');
 $('eventsTable').innerHTML='<thead><tr><th>Event</th><th>Date</th><th>Source</th><th>Description</th><th class="num">Amount</th></tr></thead><tbody>'+r.events.slice().sort((a,b)=>a.day-b.day).map(e=>`<tr><td>${escape(e.id)}</td><td>${escape(e.date)}</td><td>${escape(e.kind)}</td><td>${escape(e.label)}</td><td class="num">${money(e.amount)}</td></tr>`).join('')+'</tbody>';
 renderLog();
}
function renderInvoices(){
 let filter=$('apFilter').value;const rows=report.invoices.filter(v=>filter==='all'||v.action===filter);
 $('invoiceTable').innerHTML='<thead><tr><th>Invoice / vendor</th><th>Due date</th><th class="num">Amount</th><th>Decision</th><th>Planned date</th><th class="num">Net payment</th><th></th></tr></thead><tbody>'+rows.map(v=>`<tr><td><strong>${escape(v.vendor)}</strong><span class="sub">${escape(v.id)} · ${escape(v.ref)} · ${escape(v.category)}</span></td><td>${escape(v.dueDate)}</td><td class="num">${money(v.amount)}</td><td>${tag(v.action,tone(v.action))}</td><td>${v.paymentDate||'Hold'}</td><td class="num">${money(v.plannedAmount)}</td><td><button class="compact-btn" data-review="${escape(v.id)}">Inspect</button></td></tr>`).join('')+'</tbody>';
 document.querySelectorAll('[data-review]').forEach(b=>b.addEventListener('click',()=>openReview(report.invoices.find(v=>v.id===b.dataset.review))));
}
function openReview(v){currentDecision=v;$('dialogTitle').textContent=v.id+' · '+(v.vendor||'Treasury');$('dialogEvidence').textContent=v.reason;$('reviewNotes').value='';$('decisionDialog').showModal();}
$('decisionDialog').addEventListener('close',()=>{const val=$('decisionDialog').returnValue;if(!currentDecision||!['approve','escalate'].includes(val))return;log.unshift({ref:currentDecision.id,decision:val==='approve'?'Simulated review acknowledged':'Escalated to finance owner',note:$('reviewNotes').value||'No reviewer note',scenario:report.scenarioName,time:new Date().toLocaleString()});currentDecision=null;renderLog();});
function renderLog(){ $('reviewLog').innerHTML=log.length?log.map(x=>`<div class="logitem"><b>${escape(x.ref)} · ${escape(x.decision)}</b> <span class="muted">(${escape(x.scenario)} / ${escape(x.time)})</span><p>${escape(x.note)}</p></div>`).join(''):'No review acknowledgments in this session.';}
$('clearLog').addEventListener('click',()=>{log=[];renderLog()});
$('approveSweep').addEventListener('click',()=>openReview({id:'TREASURY',vendor:'Hypothetical allocation',reason:`Model proposes ${money(report.metrics.sweep)} at ${report.metrics.apy}% illustrative APY. Minimum remaining reserve cushion ${money(report.metrics.minHeadroom-report.metrics.sweep)}. This is a simulation only.`}));
$('apFilter').addEventListener('change',()=>report&&renderInvoices());
async function load(){
 const seq=++loadSeq,scenario=$('scenario').value,apy=Number($('apy').value),buffer=Number($('buffer').value);
 if(!Number.isFinite(apy)||apy<0||apy>20||!Number.isFinite(buffer)||buffer<0||buffer>100000){$('notice').textContent='Enter an APY between 0 and 20 and contingency between $0 and $100,000.';return;}
 status('Calculating…');$('run').disabled=true;$('recalculate').disabled=true;$('notice').textContent='';
 try{
   const response=await fetch('/api/forecast?'+new URLSearchParams({scenario,apy,buffer}),{cache:'no-store'});
   if(!response.ok)throw Error('API unavailable');
   let data=await response.json(); if(!data.metrics)throw Error('invalid response');
   if(seq!==loadSeq)return;report=data;status('Python engine · live','good');
 }catch(e){
   try{ if(!fallback){const resp=await fetch('/scenarios.json');if(!resp.ok)throw Error('snapshot unavailable');fallback=await resp.json();}
   if(seq!==loadSeq)return;report=fallback[scenario];if(apy!==4.25||buffer!==5000){$('apy').value=4.25;$('buffer').value=5000;$('notice').textContent='Live API unavailable; displaying a verified precomputed snapshot at 4.25% APY and $5,000 contingency.';}
   status('Python snapshot','warn');
   }catch(_){if(seq!==loadSeq)return;status('Model unavailable','bad');$('notice').textContent='Could not load forecast. Please refresh or run the project locally.';}
 }finally{if(seq===loadSeq){$('run').disabled=false;$('recalculate').disabled=false;if(report)render();}}
}
$('run').addEventListener('click',load);$('recalculate').addEventListener('click',load);$('scenario').addEventListener('change',load);
function download(filename,rows){const csv=rows.map(row=>row.map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(',')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'})),a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function exportModel(){if(!report)return;const rows=[['Week','Opening cash','Shopify net receipts','Wholesale AR collected','Operating payments','AP payments','Closing cash','Lowest daily cash','Maximum reserve','Minimum daily headroom','Checking post sweep']];report.weekly.forEach((w,i)=>{const n=i+2;rows.push([w.week,i===0?w.opening:'=G'+(n-1),w.shopify,w.ar,w.opex,w.ap,`=B${n}+C${n}+D${n}-E${n}-F${n}`,w.minCash,w.floor,w.minHeadroom,`=G${n}-${report.metrics.sweep}`])});download('sentinel-'+report.scenario+'-13week-formula-model.csv',rows)}
$('export').addEventListener('click',exportModel);$('export2').addEventListener('click',exportModel);$('exportEvents').addEventListener('click',()=>report&&download('sentinel-'+report.scenario+'-source-events.csv',[['ID','Date','Kind','Amount','Description'],...report.events.map(e=>[e.id,e.date,e.kind,e.amount,e.label])]));
load();
