export function edit(a,b) {
  let r=Array.from({length:b.length+1},(_,i)=>i);
  for(let i=0;i<a.length;i++){
    const n=[i+1];
    for(let j=0;j<b.length;j++) n.push(Math.min(n[j]+1,r[j+1]+1,r[j]+(a[i]!==b[j])));
    r=n;
  }
  return r[b.length];
}
export const norm=s=>String(s??'').normalize('NFC').toLocaleLowerCase().trim();
const words=s=>norm(s).match(/[\p{L}\p{M}]+/gu)||[];
const pair=(a,b)=>JSON.stringify([a,b].sort());
export {pair};

export function cardsFrom(data,privateMode){
  const cards=[];
  for(const e of data.entries||[]){
    if(privateMode){
      for(const v of e.variants){
        const id=e.id+'::'+v.form;
        const contexts=e.observations.filter(r=>r.form===v.form);
        cards.push({id,group:'g:'+e.id,form:v.form,lang:'Csángó',sense:e.sense===e.id||e.sense===norm(v.form)?'':e.sense,
          hu:e.hu||'',ro:e.ro||'',contexts});
      }
    }else{
      const forms=[{form:e.lemma,lang:'Hungarian'},
        ...(e.attested||[]).map(x=>({form:x.form,lang:'Csángó'})),
        ...(e.romanian||[]).filter(x=>x.evidence==='documented').map(x=>({form:x.form,lang:'Romanian'}))];
      const seen=new Set();
      for(const f of forms){
        if(!f.form||seen.has(f.lang+':'+f.form)) continue;
        seen.add(f.lang+':'+f.form);
        cards.push({id:e.id+'::'+f.lang+'::'+f.form,group:'g:'+e.id,form:f.form,lang:f.lang,
          sense:e.sense||'',hu:e.lemma||'',ro:(e.romanian||[]).map(x=>x.form).join(', '),
          contexts:[],sources:[...(e.attested||[]),...(e.romanian||[])]});
      }
    }
  }
  return cards;
}
export function initial(cards){
  const groups=new Map();
  for(const c of cards){
    if(!groups.has(c.group)) groups.set(c.group,{id:c.group,members:[],canonical:c.id,approved:false});
    groups.get(c.group).members.push(c.id);
  }
  return {version:1,next:1,groups:[...groups.values()],rejected:[]};
}
export function validate(state,cards){
  if(state?.version!==1||!Array.isArray(state.groups)||!Array.isArray(state.rejected)||
     !Number.isSafeInteger(state.next)||state.next<1) return false;
  const ids=new Set(cards.map(c=>c.id)), used=new Set(), groups=new Set();
  for(const g of state.groups){
    if(typeof g.id!=='string'||groups.has(g.id)||!Array.isArray(g.members)||!g.members.length||
       !g.members.includes(g.canonical)||typeof g.approved!=='boolean') return false;
    groups.add(g.id);
    for(const id of g.members){if(!ids.has(id)||used.has(id))return false;used.add(id);}
  }
  return used.size===ids.size&&state.rejected.every(x=>{
    try {const p=JSON.parse(x);return p.length===2&&p[0]!==p[1]&&p.every(id=>ids.has(id));}
    catch{return false;}
  });
}
export function combine(state,groupIds,target){
  const s=structuredClone(state), dest=s.groups.find(g=>g.id===target);
  if(!dest) return s;
  const merging=s.groups.filter(g=>groupIds.includes(g.id)&&g.id!==target);
  if(!merging.length)return s;
  dest.members.push(...merging.flatMap(g=>g.members));dest.approved=false;
  s.groups=s.groups.filter(g=>!merging.includes(g));
  const moved=new Set(dest.members);
  s.rejected=s.rejected.filter(k=>!JSON.parse(k).every(id=>moved.has(id)));
  return s;
}
export function separate(state,cardId){
  const s=structuredClone(state), g=s.groups.find(x=>x.members.includes(cardId));
  if(!g||g.members.length===1)return s;
  g.members=g.members.filter(x=>x!==cardId);g.approved=false;
  if(g.canonical===cardId)g.canonical=g.members[0];
  let id;do{id='review:'+s.next++;}while(s.groups.some(x=>x.id===id));
  s.groups.push({id,members:[cardId],canonical:cardId,approved:false});
  return s;
}
export function move(state,cardId,target){
  const source=state.groups.find(g=>g.members.includes(cardId));
  if(!source||source.id===target)return state;
  const next=separate(state,cardId);
  const isolated=next.groups.find(g=>g.members.length===1&&g.members[0]===cardId);
  return isolated?combine(next,[isolated.id],target):state;
}
const stop=new Set('a az es és the and de la sa se în un o cu pe este si hogy nem egy'.split(' '));
function terms(s){return words(s).filter(w=>w.length>2&&!stop.has(w));}
export function features(cards){
  const df=new Map(), raw=new Map();
  for(const c of cards){
    const meaning=new Set(terms([c.sense,c.hu,c.ro].join(' ')).filter(w=>w!==norm(c.form)));
    const context=new Set(terms((c.contexts||[]).slice(0,30).map(r=>r.context).join(' '))
      .filter(w=>w!==norm(c.form)));
    raw.set(c.id,{meaning,context});
    for(const w of context)df.set(w,(df.get(w)||0)+1);
  }
  const weight=w=>1+Math.log((cards.length+1)/(1+(df.get(w)||0)));
  return {raw,weight};
}
function overlap(a,b,weight=()=>1){
  let n=0,x=0,y=0;
  for(const w of a){x+=weight(w);if(b.has(w))n+=weight(w);}
  for(const w of b)y+=weight(w);
  return x&&y?n/Math.sqrt(x*y):0;
}
export function rank(a,b,f){
  const x=f.raw.get(a.id),y=f.raw.get(b.id);
  const meaning=overlap(x.meaning,y.meaning);
  const context=overlap(x.context,y.context,f.weight);
  const l=norm(a.form),r=norm(b.form);
  const spelling=Math.abs(l.length-r.length)>3?0:1-edit(l,r)/Math.max(l.length,r.length,1);
  const score=0.55*meaning+0.30*context+0.15*Math.max(0,spelling);
  const reasons=[];
  if(meaning)reasons.push('shared meaning');
  if(context)reasons.push('shared context');
  if(spelling>0.5)reasons.push('similar spelling');
  return {score,reasons};
}
export function suggestions(group,state,cards,feat,limit=8){
  const byId=new Map(cards.map(c=>[c.id,c])), rejected=new Set(state.rejected);
  const candidates=[];
  for(const g of state.groups){
    if(g.id===group.id)continue;
    if(group.members.some(a=>g.members.some(b=>rejected.has(pair(a,b)))))continue;
    let best={score:0,reasons:[]};
    for(const a of group.members)for(const b of g.members){
      const hit=rank(byId.get(a),byId.get(b),feat);
      if(hit.score>best.score)best=hit;
    }
    if(best.score>0)candidates.push({group:g,...best});
  }
  return candidates.sort((a,b)=>b.score-a.score||a.group.id.localeCompare(b.group.id)).slice(0,limit);
}
