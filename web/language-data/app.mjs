import {STATUS,normalize,domainName,status,dateLabel,metrics,filterEntries} from './dashboard.mjs';
const $=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString('en-US');
const el=(tag,text,cls)=>{const a=document.createElement(tag);if(text!==undefined)a.textContent=text;if(cls)a.className=cls;return a;};
const link=(text,url)=>{const a=el('a',text);a.href=url;a.rel='noopener noreferrer';return a;};
const add=(parent,...items)=>parent.append(...items);
const empty=text=>el('div',text,'empty');
const ordinal=n=>n+([11,12,13].includes(n%100)?'th':({1:'st',2:'nd',3:'rd'})[n%10]??'th');
const pageSize=25;
let data, page=0, filtered=[], sourceMap;
function renderMetrics(){
  const m=metrics(data.entries), total=data.entries.length, documented=m.counts.one+m.counts.many;
  $('banner').textContent=(data.release_approval
    ? 'Released inventory: '+data.inventory_scope+'.'
    : 'Coverage baseline only · The full Hungarian dictionary, reviewed etymology and Northern Csángó mappings are not yet cleared for public release.')
    +' Unknown does not mean absent from the dialect.';
  for(const [label,value,description] of [
    ['Hungarian headwords',fmt(m.headwords),fmt(total)+' distinct sense records'],
    ['Documented senses',fmt(documented),total?(documented/total*100).toFixed(1)+'% of released inventory':'No released inventory'],
    ['With historical evidence',fmt(m.dated),'Attestations or estimates'],
    ['Romanian-derived proposals',fmt(m.proposals),'Senses with released hypotheses']
  ]){const card=el('div',undefined,'metric');add(card,el('div',label,'label'),el('div',value,'number'),el('small',description));$('kpis').append(card);}
  const stack=el('div',undefined,'stackbar'), legend=el('div',undefined,'legend');
  for(const k of Object.keys(STATUS)){const n=m.counts[k];const pct=total?n/total*100:0;const segment=el('div',undefined,'bar-'+k);segment.style.width=pct+'%';stack.append(segment);
    const row=el('div');add(row,el('span',undefined,'bar-'+k),el('span',STATUS[k]),el('b',fmt(n)),el('span',pct.toFixed(1)+'%','pct'));legend.append(row);}
  add($('coverage'),stack,legend);
  function bars(target, values, denom, noData){
    if(!values.length){target.append(empty(noData));return;}
    for(const [label,n] of values){const row=el('div',undefined,'hbar'),track=el('div',undefined,'track'),fill=el('div');fill.style.width=(denom?n/denom*100:0)+'%';track.append(fill);add(row,el('span',label),track,el('b',fmt(n)));target.append(row);}
  }
  const centuries=Object.entries(m.timeline).sort((a,b)=>{
    if(a[0].startsWith('Unknown'))return 1;if(b[0].startsWith('Unknown'))return -1;return parseInt(a[0])-parseInt(b[0]);});
  bars($('centuries'),centuries.map(([k,n])=>[k.endsWith('c')?ordinal(parseInt(k))+' century':k,n]),total,'No released dates.');
  bars($('settlements'),Object.entries(m.villages).sort((a,b)=>b[1]-a[1]),total,'No publicly released, reviewed settlement mappings yet.');
}
function dateText(e){
  if(!e.dates.length)return 'Unknown';
  // Sort attestations before estimates; keep headword/sense labels explicit.
  const ordered=[...e.dates].sort((a,b)=>(a.date_type!=='attestation')-(b.date_type!=='attestation') ||
    (a.scope!=='sense')-(b.scope!=='sense') || (a.lower??a.upper)-(b.lower??b.upper));
  const first=ordered[0];
  return dateLabel(first)+' · '+first.scope+' '+first.date_type+(ordered.length>1?' (+'+(ordered.length-1)+')':'');
}
function detail(e){
  $('detailTitle').textContent=e.lemma;
  const body=$('detailBody');body.replaceChildren(el('p',e.sense+' · '+e.pos+' · '+domainName(e.domain)));
  const source=sourceMap.get(e.inventory_source);
  body.append(el('small','Inventory: '+source.name));
  function section(title, rows, render){
    const sec=el('section',undefined,'detail-section');sec.append(el('h3',title));
    if(!rows.length)sec.append(empty('No released evidence.'));
    for(const row of rows){const a=el('div',undefined,'evidence');a.append(el('b',render(row)));
      const s=sourceMap.get(row.source_id);a.append(el('small','Evidence: '+row.locator+' · Review: '+row.review_ref),link(s.name,s.url));sec.append(a);}
    body.append(sec);
  }
  section('Etymology and historical attestation',e.dates,d=>dateLabel(d)+' · '+d.scope+' '+d.date_type+(d.origin?' · '+d.origin:''));
  section('Documented Northern Csángó forms',e.attested,a=>a.form+' · '+a.settlement);
  section('Romanian-derived synthetic hypotheses',e.synthetic,a=>a.form+' · Romanian: '+a.romanian+' · '+a.status+' (not attested)');
  $('detail').showModal();
}
function renderTable(){
  const tbody=$('results');tbody.replaceChildren();
  const subset=filtered.slice(page*pageSize,(page+1)*pageSize);
  if(!subset.length){const tr=el('tr'),td=el('td','No matching records.');td.colSpan=5;tr.append(td);tbody.append(tr);}
  for(const entry of subset){
    const tr=el('tr'), hu=el('td'),button=el('button',entry.lemma,'record');button.addEventListener('click',()=>detail(entry));add(hu,button,el('small',entry.sense+' · '+entry.pos));
    const date=el('td',dateText(entry),entry.dates.length?'':'missing');
    const forms=[...new Map(entry.attested.map(a=>[normalize(a.form),a.form])).values()];
    const cs=el('td',forms.length?forms.join(', '):'No released match',forms.length?'':'missing');
    const proposals=[...new Set(entry.synthetic.map(a=>a.form+' ← '+a.romanian))];
    const synthetic=el('td',proposals.length?proposals.join(', '):'—',proposals.length?'':'missing');
    const badge=el('td');badge.append(el('span',STATUS[status(entry)],'tag '+status(entry)));
    add(tr,hu,date,cs,synthetic,badge);tbody.append(tr);
  }
  const pages=Math.max(1,Math.ceil(filtered.length/pageSize));$('resultCount').textContent=filtered.length?fmt(page*pageSize+1)+'–'+fmt(Math.min((page+1)*pageSize,filtered.length))+' of '+fmt(filtered.length)+' senses':'0 senses';
  $('page').textContent=(page+1)+' / '+pages;$('prev').disabled=page===0;$('next').disabled=page+1>=pages;
}
function apply(){
  filtered=filterEntries(data.entries,{query:$('search').value,status:$('status').value,domain:$('domain').value,date:$('date').value,village:$('village').value});page=0;renderTable();
}
function initialize(){
  sourceMap=new Map(data.sources.map(s=>[s.id,s]));$('scope').textContent=data.inventory_scope;
  for(const value of [...new Set(data.entries.map(x=>x.domain))].sort()){const o=el('option',domainName(value));o.value=value;$('domain').append(o);}
  for(const value of Object.keys(metrics(data.entries).villages).sort()){const o=el('option',value);o.value=value;$('village').append(o);}
  for(const id of ['search','status','domain','date','village'])$(id).addEventListener(id==='search'?'input':'change',apply);
  $('prev').addEventListener('click',()=>{if(page>0){page--;renderTable();}});
  $('next').addEventListener('click',()=>{if((page+1)*pageSize<filtered.length){page++;renderTable();}});
  document.querySelectorAll('.nav a').forEach(a=>a.addEventListener('click',()=>{document.querySelectorAll('.nav a').forEach(x=>x.classList.toggle('selected',x===a));}));
  for(const s of data.sources){const row=el('div',undefined,'source');add(row,link(s.name,s.url),el('small',s.attribution+' · '+s.license),el('small','Redistribution basis: '+s.redistribution_ref));$('sourceList').append(row);}
  renderMetrics();apply();
}
async function researchSummary(){
  const response=await fetch('./research-summary.json');
  if(!response.ok)return;
  const summary=await response.json();
  if(summary.schema_version!==1 || !summary.b06)return;
  const b=summary.b06, section=el('section',undefined,'source');
  section.append(el('h2','Private research coverage'),
    el('p',fmt(b.forms)+' observed forms · '+fmt(b.tokens)+' train token occurrences.'),
    el('p','Top 100 forms account for '+fmt(b.top_100_tokens)+' occurrences.'),
    el('p',fmt(b.historical_surface_matches)+' historical surface match; spelling overlap does not establish meaning.'),
    el('p',fmt(b.inferred_forms)+' inferred · '+fmt(b.documented_forms)+' documented · '+
      fmt(b.independently_verified_forms)+' independently verified Hungarian mappings.'));
  if(summary.c01){
    const c=summary.c01;
    section.append(el('h3','ÚESz automated PDF-text diagnostic'),
      el('p','Fresh sample of '+fmt(c.sample)+' entries. Shared entry boundaries limit independence.'));
    for(const [key,label] of [['headword','Headword'],['earliest_year','Earliest year'],['origin_class','Origin class']]){
      const f=c[key];
      section.append(el('p',label+' · '+fmt(f.scored)+'/'+fmt(c.sample)+' scorable · precision '+
        (100*f.precision).toFixed(1)+'% · recall '+(100*f.recall).toFixed(1)+'%'));
    }
    section.append(el('p','Formal eight-field 95% acceptance remains unmet. No full extraction is released.'));
  }
  $('kpis').after(section);
}
try{
  const response=await fetch('./snapshot.json');
  if(!response.ok)throw new Error('Snapshot not available');
  data=await response.json();
  if(data.schema_version!==1)throw new Error('Unsupported snapshot');
  initialize();
  researchSummary().catch(()=>{});
}catch(e){$('banner').textContent='Unable to load public snapshot: '+e.message;}

