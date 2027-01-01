const $ = id => document.getElementById(id);
const norm = s => String(s ?? '').normalize('NFC').toLocaleLowerCase().trim();
export function edit(a,b) {
  let r = Array.from({length:b.length+1},(_,i)=>i);
  for(let i=0;i<a.length;i++){
    const n=[i+1];
    for(let j=0;j<b.length;j++) n.push(Math.min(n[j]+1,r[j+1]+1,r[j]+(a[i]!==b[j])));
    r=n;
  }
  return r[b.length];
}
export function summarize(rows) {
  const docs = r => JSON.stringify([r.village,r.source,r.document]);
  const villages = [...new Set(rows.map(r=>r.village))];
  const variants = [...new Set(rows.map(r=>r.form))].sort().map(form=>{
    const hits=rows.filter(r=>r.form===form);
    const adjusted= villages.reduce((sum,v)=>{
      const all=new Set(rows.filter(r=>r.village===v).map(docs));
      const sub=new Set(hits.filter(r=>r.village===v).map(docs));
      return sum+sub.size/all.size;
    },0)/(villages.length||1);
    return {form,count:hits.length,raw:hits.length/rows.length,adjusted,
      documents:new Set(hits.map(docs)).size};
  });
  const best=[...variants].sort((a,b)=>b.adjusted-a.adjusted||b.documents-a.documents||
    (a.form<b.form?-1:a.form>b.form?1:0))[0];
  return {variants,best,provisional:!best||best.documents<3};
}
function el(tag, text) { const n=document.createElement(tag); if(text!==undefined)n.textContent=text; return n; }
function options(id,values) {
  for(const v of [...new Set(values.filter(Boolean))].sort()) {const o=el('option',v);o.value=v;$(id).append(o);}
}
async function start(){
  const response=await fetch('atlas.json',{cache:'no-store'});
  if(!response.ok) throw Error('Authorized local atlas is unavailable.');
  const data=await response.json(), entries=data.entries;
  const rows=entries.flatMap(e=>e.observations);
  $('notice').textContent='Local research · Observed frequencies are not pronunciation probabilities. Recommendations are provisional unless reviewed.';
  options('village',data.villages); options('source',rows.map(r=>r.source));
  options('pos',entries.map(e=>e.pos));options('status',entries.map(e=>e.status));
  options('period',rows.map(r=>r.period));
  let page=0;
  const ids=['query','village','source','pos','status','period','freq','support','sort'];
  function render(){
    const q=norm($('query').value), v=$('village').value, s=$('source').value, p=$('period').value;
    const results=[];
    for(const e of entries){
      if($('pos').value && e.pos!==$('pos').value || $('status').value && e.status!==$('status').value) continue;
      const subset=e.observations.filter(r=>(!v||r.village===v)&&(!s||r.source===s)&&(!p||r.period===p));
      if(!subset.length) continue;
      const summary=summarize(subset);
      if($('freq').value==='rare' && subset.length>2 || $('freq').value==='common' && subset.length<3) continue;
      if($('support').value && ($('support').value==='provisional')!==summary.provisional) continue;
      const terms=[e.hu,e.ro,e.sense,...summary.variants.map(x=>x.form)].map(norm);
      const rank=!q?0:terms.some(t=>t===q)?0:terms.some(t=>t.includes(q))?1:
        terms.some(t=>Math.abs(t.length-q.length)<=2&&edit(t,q)<=2)?2:9;
      if(rank<9) results.push({e,subset,summary,rank});
    }
    results.sort((a,b)=>a.rank-b.rank||($('sort').value==='count'?b.subset.length-a.subset.length:0)||
      a.e.sense.localeCompare(b.e.sense));
    $('metrics').replaceChildren(...[
      ['Senses',results.length],['Occurrences',results.reduce((n,r)=>n+r.subset.length,0)],
      ['Variants',results.reduce((n,r)=>n+r.summary.variants.length,0)],
      ['Provisional',results.filter(r=>r.summary.provisional).length]
    ].map(([label,n])=>{const box=el('div');box.className='panel';box.append(el('small',label),el('h2',n));return box;}));
    const pages=Math.max(1,Math.ceil(results.length/20));page=Math.min(page,pages-1);
    const nodes=results.slice(page*20,page*20+20).map(({e,subset,summary})=>{
      const d=el('details');d.className='panel';
      d.append(el('summary',e.sense+' · '+summary.best.form+' · '+subset.length+' occurrences'));
      d.append(el('p','Hungarian: '+(e.hu||'Unknown')+' · Romanian: '+(e.ro||'Unknown')+' · '+e.pos));
      d.append(el('p','Global: '+e.canonical+' · Filtered: '+summary.best.form+
        ' · '+(summary.provisional?'Provisional':'Supported')+' · '+e.status));
      const speakers=new Set(subset.map(r=>r.speaker_hash).filter(Boolean));
      d.append(el('small',new Set(subset.map(r=>r.document)).size+' documents · '+
        speakers.size+' provisional speaker groups'));
      if(e.candidates?.length){
        const suggestions=el('details');suggestions.append(el('summary','Similar spellings for review'));
        for(const c of e.candidates){
          const button=el('button',c.form+' · spelling score '+c.orthographic_score);
          button.onclick=()=>{$('query').value=c.form;page=0;render();};suggestions.append(button);
        }
        d.append(suggestions);
      }
      for(const x of summary.variants){
        const row=el('div',x.form+' · '+x.count+' · raw '+(100*x.raw).toFixed(1)+'% · adjusted '+(100*x.adjusted).toFixed(1)+'%');
        const bar=el('progress');bar.max=1;bar.value=x.adjusted;row.append(bar);d.append(row);
        const villages={};for(const r of subset.filter(r=>r.form===x.form)) villages[r.village]=(villages[r.village]||0)+1;
        d.append(el('small',Object.entries(villages).map(([k,n])=>k+': '+n).join(' · ')));
      }
      const evidence=el('details');evidence.append(el('summary','Original contexts and sources'));
      for(const r of subset) evidence.append(el('p',r.context+' · '+r.village+' · '+r.source+' / '+r.document+
        ' · '+(r.locator||'')+' · '+r.split));
      d.append(evidence);return d;
    });
    $('results').replaceChildren(...(nodes.length?nodes:[el('p','No matching observations.')]));
    $('page').textContent=(page+1)+' / '+pages;$('prev').disabled=page===0;$('next').disabled=page===pages-1;
  }
  for(const id of ids) $(id).addEventListener('input',()=>{page=0;render();});
  $('prev').onclick=()=>{page--;render();};$('next').onclick=()=>{page++;render();};render();
}
if(typeof document!=='undefined') start().catch(e=>{$('notice').textContent=e.message;});
