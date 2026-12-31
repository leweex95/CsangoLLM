import {STATES,LABELS,CURRENT_YEAR,clampYear,dateLabel,prepare,classify,filterEntries,
  distribution,statsAt,sortEntries,mappingStatus} from './dashboard.mjs';
import {fixture} from './fixture.mjs';
const $=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString('en-US');
const el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!==undefined)x.textContent=text;if(cls)x.className=cls;return x;};
const opt=(select,value,label=value)=>{const x=el('option',label);x.value=value;select.append(x);};
const names={high:'High',medium:'Medium',low:'Low',unknown:'Unknown',uncertain:'Uncertain',
  documented:'Documented',synthetic:'Synthetic only',unmapped:'Unmapped'};
const pageSize=25, filterIds=['search','state','origin','source','confidence','mapping','evidence','from','to'];
let publicData,data,entries=[],base=[],shown=[],dist,year=1500,page=0,descending=false,demo=false,frame=0;
$('slider').max=$('year').max=CURRENT_YEAR;
for(const y of [900,1200,1500,1800,CURRENT_YEAR])$('ticks').append(el('span',String(y)));
for(const k of STATES)opt($('state'),k,LABELS[k]);
for(const k of ['high','medium','low','unknown','uncertain'])opt($('confidence'),k,names[k]);
for(const k of ['documented','synthetic','unmapped'])opt($('mapping'),k,names[k]);
function options(){
  for(const id of ['origin','source'])$(id).replaceChildren(el('option',id==='origin'?'All origins':'All sources'));
  $('origin').firstChild.value=$('source').firstChild.value='';
  const origins=new Set(entries.flatMap(e=>[e.origin||'unknown',...(e.dates??[]).map(d=>d.origin||'unknown')]));
  origins.add('unknown');
  for(const o of [...origins].sort())opt($('origin'),o);
  for(const s of data.sources)opt($('source'),s.id,s.name);
}
function activate(d){
  data=d;entries=prepare(d.entries);options();
  $('modeLabel').textContent=demo?'Synthetic demo':d.mode==='private'?'Private local research':'Public inventory';
  $('demo').textContent=demo?'Return to inventory':'Explore synthetic demo';
  $('scope').textContent=(demo?'Artificial fixture: ':'Inventory scope: ')+d.inventory_scope+(d.quarantined_count?' · '+fmt(d.quarantined_count)+' quarantined records or senses excluded':'');
  for(const id of filterIds)$(id).value='';
  renderSources();rebuild();
}
function renderSources(){
  const target=$('sourceList');target.replaceChildren();
  for(const s of data.sources){
    const row=el('div',undefined,'source');row.append(el('b',s.name),el('small',
      [s.attribution,s.license,s.redistribution_ref??s.research_ref].filter(Boolean).join(' · ')));
    if(/^https:\/\//i.test(s.url??'')){const a=el('a','Source ↗');a.href=s.url;a.rel='noopener noreferrer';row.append(a);}
    target.append(row);
  }
}
function filters(){
  return Object.fromEntries(filterIds.filter(k=>k!=='state').map(k=>[k==='search'?'query':k,$(k).value]));
}
function rebuild(){
  const f=filters();
  base=sortEntries(filterEntries(entries,f),$('sort').value,descending);
  dist=distribution(base);page=0;drawChart();update();
}
function update(){
  if(!dist)return;
  $('slider').value=$('year').value=year;
  $('slider').style.setProperty('--progress',((year-900)/(CURRENT_YEAR-900)*100)+'%');
  const s=statsAt(dist,year),pct=n=>s.total?(100*n/s.total).toFixed(1)+'%':'—';
  const share=s.hungarianShare;
  const cards=[
    ['Hungarian retained',share===null?'—':(share*100).toFixed(1)+'%',fmt(s.retained)+' senses · of resolved','hu'],
    ['Romanian substituted',share===null?'—':((1-share)*100).toFixed(1)+'%',fmt(s.substituted)+' senses · of resolved','ro'],
    ['Resolved coverage',pct(s.resolved),fmt(s.resolved)+' of '+fmt(s.total)+' senses',''],
    ['Unresolved',fmt(s.uncertain+s.missing),fmt(s.uncertain)+' uncertain · '+fmt(s.missing)+' no equivalent','']
  ];
  $('metrics').replaceChildren(...cards.map(([label,value,sub,cls])=>{
    const a=el('article',undefined,'metric '+cls);a.append(el('div',label,'label'),el('strong',value),el('small',sub));return a;
  }));
  $('summary').textContent=fmt(s.total)+' total senses · '+fmt(s.unknownDates)+' without a sense date · '+fmt(s.noTranslation)+' without a qualifying Romanian equivalent';
  $('chartYear').textContent='Cutoff · '+year;
  const marker=$('marker');if(marker){const x=chartX(year);marker.setAttribute('x1',x);marker.setAttribute('x2',x);}
  shown=$('state').value?base.filter(e=>classify(e,year)===$('state').value):base;
  page=Math.min(page,Math.max(0,Math.ceil(shown.length/pageSize)-1));renderTable();
}
function setYear(y){if(!Number.isFinite(y))return;year=clampYear(y);page=0;update();}
const chartX=y=>42+(y-900)/(CURRENT_YEAR-900)*844;
function drawChart(){
  const svg=$('chart'), yPos=n=>194-n*174;
  let markup='';
  for(const v of [0,.5,1]){
    const y=yPos(v);
    markup+='<line x1="42" x2="886" y1="'+y+'" y2="'+y+'" stroke="#59716f" stroke-dasharray="3 5"/>'
      +'<text x="34" y="'+(y+4)+'" text-anchor="end" fill="#bed0cb" font-size="12">'+Math.round(v*100)+'%</text>';
  }
  if(dist.total){
    const colors=['#45a995','#dfa64b','#89979e','#a594c8'];
    const cumulative=new Float64Array(dist.years.length);
    STATES.forEach((k,index)=>{
      const bottom=[],top=[];
      for(let i=0;i<dist.years.length;i++){
        const x=chartX(900+i),lo=cumulative[i]/dist.total;
        cumulative[i]+=dist.years[i][k];
        bottom.push(x.toFixed(1)+','+yPos(lo).toFixed(1));
        top.push(x.toFixed(1)+','+yPos(cumulative[i]/dist.total).toFixed(1));
      }
      markup+='<path d="M'+top.join(' L')+' L'+bottom.reverse().join(' L')+' Z" fill="'+colors[index]+'"/>';
    });
  }else markup+='<text x="464" y="108" text-anchor="middle" fill="#bed0cb" font-size="16">No matching records</text>';
  for(const y of [900,1200,1500,1800,CURRENT_YEAR]){
    markup+='<text x="'+chartX(y)+'" y="224" text-anchor="'+(y===900?'start':y===CURRENT_YEAR?'end':'middle')
      +'" fill="#bed0cb" font-size="13">'+y+'</text>';
  }
  markup+='<line id="marker" x1="'+chartX(year)+'" x2="'+chartX(year)+'" y1="10" y2="198" stroke="#fff" stroke-width="2"/>';
  svg.innerHTML=markup;
}
function showDetail(e){
  $('detailTitle').textContent=e.lemma+' · '+e.sense;
  const body=$('detailBody');body.replaceChildren(el('p',e.pos+' · '+e.id));
  const sources=new Map(data.sources.map(s=>[s.id,s]));
  function section(title,rows,describe){
    const sec=el('section',undefined,'detail-section');sec.append(el('h3',title));
    if(!rows.length)sec.append(el('p','No evidence in this inventory.','muted'));
    for(const r of rows){
      const item=el('div',undefined,'evidence');item.append(el('b',describe(r)),
        el('small',[sources.get(r.source_id)?.name,r.locator,r.review_ref].filter(Boolean).join(' · ')));sec.append(item);
    }
    body.append(sec);
  }
  if(e.c02)body.append(el('p','C02 record '+e.c02.record_id+' · homonym '+(e.c02.homonym??'unspecified')+' · sense '+(e.c02.sense_id??'unspecified')+' · SHA-256 '+e.c02.source_sha256+' · '+e.c02.locator));
  section('Historical evidence',e.dates??[],d=>dateLabel(d)+' · '+d.scope+' '+d.date_type+' · '+(d.confidence??'unknown')+' confidence · '+(d.origin??'unknown origin'));
  section('Romanian alternatives',e.romanian??[],r=>r.form+' · '+r.confidence+' · '+r.evidence);
  section('Documented Northern Csángó',e.attested??[],r=>r.form+' · '+(r.settlement??'Locality unknown'));
  section('Synthetic proposals',e.synthetic??[],r=>r.form+' ← '+r.romanian+' · '+r.status+' (not attested)');
  $('detail').showModal();
}
function renderTable(){
  const body=$('results');body.replaceChildren();
  for(const e of shown.slice(page*pageSize,(page+1)*pageSize)){
    const row=el('tr'),hu=el('td'),button=el('button',e.lemma,'record');
    button.addEventListener('click',()=>showDetail(e));
    hu.append(button,el('small',e.sense+' · '+e.pos));
    const date=el('td',dateLabel(e.date));date.append(el('small',e.confidence+' confidence'));
    if(e.date)date.append(el('small',e.date.scope+' '+e.date.date_type));
    const ro=el('td',(e.romanian??[]).map(r=>r.form).join(', ')||'—');
    const cs=el('td',(e.attested??[]).map(r=>r.form).join(', ')||'—');
    if(e.synthetic?.length)cs.append(el('small','Synthetic: '+e.synthetic.map(r=>r.form).join(', ')));
    const state=classify(e,year),status=el('td');status.append(el('span',LABELS[state],'pill '+state));
    [hu,date,ro,cs,status].forEach((cell,i)=>cell.dataset.label=['Headword','First date','Romanian','Documented Csángó','Scenario'][i]);
    row.append(hu,date,ro,cs,status);body.append(row);
  }
  if(!shown.length){const tr=el('tr'),td=el('td','No matching senses.');td.colSpan=5;tr.append(td);body.append(tr);}
  const pages=Math.max(1,Math.ceil(shown.length/pageSize));
  $('resultCount').textContent=shown.length?fmt(page*pageSize+1)+'–'+fmt(Math.min((page+1)*pageSize,shown.length))+' of '+fmt(shown.length)+' senses':'0 senses';
  $('page').textContent=(page+1)+' / '+pages;$('prev').disabled=page===0;$('next').disabled=page+1>=pages;
}
$('slider').addEventListener('input',e=>{const y=Number(e.target.value);cancelAnimationFrame(frame);frame=requestAnimationFrame(()=>setYear(y));});
$('year').addEventListener('change',e=>{if(e.target.value!=='')setYear(Number(e.target.value));else e.target.value=year;});
$('year').addEventListener('keydown',e=>{if(e.key==='Enter'){e.target.blur();}});
function chartYear(e){
  const r=$('chart').getBoundingClientRect(),x=(e.clientX-r.left)/r.width*900;
  return clampYear(900+(x-42)/844*(CURRENT_YEAR-900));
}
$('chart').addEventListener('pointermove',e=>{
  if(!dist)return;
  const y=chartYear(e),s=statsAt(dist,y),tip=$('chartTip'),r=$('chartWrap').getBoundingClientRect();
  tip.textContent=y+' · '+fmt(s.retained)+' retained · '+fmt(s.substituted)+' substituted';
  tip.hidden=false;tip.style.left=Math.max(0,Math.min(e.clientX-r.left+8,r.width-tip.offsetWidth))+'px';tip.style.top='0px';
});
$('chart').addEventListener('pointerleave',()=>{$('chartTip').hidden=true;});
$('chart').addEventListener('click',e=>setYear(chartYear(e)));
for(const id of filterIds){
  let timer;
  $(id).addEventListener(id==='search'?'input':'change',()=>{
    clearTimeout(timer);if(id==='search')timer=setTimeout(rebuild,120);
    else if(id==='state'){page=0;update();}else rebuild();
  });
}
$('sort').addEventListener('change',rebuild);
$('reverse').addEventListener('click',()=>{descending=!descending;$('reverse').textContent=descending?'Descending ↓':'Ascending ↑';$('reverse').setAttribute('aria-pressed',String(descending));rebuild();});
$('reset').addEventListener('click',()=>{for(const id of filterIds)$(id).value='';rebuild();});
$('prev').addEventListener('click',()=>{if(page){page--;renderTable();}});
$('next').addEventListener('click',()=>{if((page+1)*pageSize<shown.length){page++;renderTable();}});
$('demo').addEventListener('click',()=>{demo=!demo;activate(demo?fixture():publicData);});
try{
  const res=await fetch('./snapshot.json');if(!res.ok)throw new Error('Snapshot unavailable');
  publicData=await res.json();if(publicData.schema_version!==1)throw new Error('Unsupported snapshot');
  activate(publicData);
}catch(e){$('scope').textContent='Unable to load inventory: '+e.message;$('modeLabel').textContent='Unavailable';$('demo').disabled=true;}

try {
  const response=await fetch('./research-summary.json');
  if(response.ok){
    const summary=await response.json();
    if(summary.schema_version===1 && summary.c01 && summary.b06){
      $('sourceList').append(el('p','C01 formal accuracy gate: '+(summary.c01.formal_gate_pass?'passed':'pending')+
        ' · B06 documented forms: '+fmt(summary.b06.documented_forms)+
        ' · Source readiness aggregates are independent of this scenario.','source'));
    }
  }
} catch {}
