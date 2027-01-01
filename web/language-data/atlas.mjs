import {cardsFrom,combine,features,initial,move,norm,pair,separate,suggestions,validate} from './atlas-match.mjs';
export {edit} from './atlas-match.mjs';
export function summarize(rows){
  const docs=r=>JSON.stringify([r.village,r.source,r.document]);
  const villages=[...new Set(rows.map(r=>r.village))];
  const variants=[...new Set(rows.map(r=>r.form))].sort().map(form=>{
    const hits=rows.filter(r=>r.form===form);
    const adjusted=villages.reduce((n,v)=>n+new Set(hits.filter(r=>r.village===v).map(docs)).size/
      new Set(rows.filter(r=>r.village===v).map(docs)).size,0)/(villages.length||1);
    return {form,count:hits.length,raw:hits.length/rows.length,adjusted,
      documents:new Set(hits.map(docs)).size};
  });
  const best=[...variants].sort((a,b)=>b.adjusted-a.adjusted||b.documents-a.documents||
    a.form.localeCompare(b.form))[0];
  return {variants,best,provisional:!best||best.documents<3};
}
const $=id=>document.getElementById(id);
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;return n;}
function button(text,fn){const b=el('button',text);b.type='button';b.onclick=fn;return b;}
async function start(connection=null){
  const mode=await (await fetch('atlas-mode.json')).json();
  const local=mode.mode==='local'||Boolean(connection);
  const data=connection?connection.payload.snapshot:
    await (await fetch(local?'atlas.json':'snapshot.json')).json();
  const cards=cardsFrom(data,local), byId=new Map(cards.map(c=>[c.id,c]));
  const feat=features(cards);
  let state=initial(cards), history=[], future=[], selected=state.groups[0]?.id, page=0, saveQueue=Promise.resolve();
  if(local){
    const saved=connection?connection.payload.board:
      await (await fetch('atlas-board-state',{cache:'no-store'})).json();
    if(saved&&validate(saved,cards))state=saved;
    selected=state.groups[0]?.id;
  }
  const notice=msg=>{$('matchNotice').textContent=msg;};
  function save(){
    if(!local){notice('Public view · Changes stay in this browser session. Export to keep a copy.');return;}
    const body=JSON.stringify(state);
    notice('Local review · Saving changes…');
    saveQueue=saveQueue.catch(()=>{}).then(async()=>{
      if(connection)await connection.bridge.request('/api/lexical-matcher/save',JSON.parse(body));
      else {
        const r=await fetch('atlas-board-state',{method:'POST',
          headers:{'Content-Type':'application/json','X-Atlas-Review':'local'},body});
        if(!r.ok)throw Error('Save failed');
      }
      notice('Local review · Changes saved on this computer.');
    }).catch(()=>notice('Could not save locally. Export your review to keep it.'));
  }
  function change(next){
    if(!validate(next,cards)||JSON.stringify(next)===JSON.stringify(state))return;
    history.push(state);future=[];state=next;render();save();
  }
  function groupOf(id){return state.groups.find(g=>g.members.includes(id));}
  function merge(ids,target){
    selected=target;change(combine(state,ids,target));
  }
  function split(id){const next=separate(state,id);selected=next.groups.find(g=>g.members.length===1&&g.members[0]===id)?.id||selected;change(next);}
  function reject(a,b){
    const next=structuredClone(state), key=pair(a,b);
    if(!next.rejected.includes(key))next.rejected.push(key);
    change(next);
  }
  function setGroup(id,fn){
    const next=structuredClone(state),g=next.groups.find(x=>x.id===id);
    if(g){fn(g);change(next);}
  }
  function select(id){selected=id;render();}
  function draggable(node,id,group=false){
    const handle=el('span','⠿ Drag', 'drag-handle');handle.draggable=true;
    handle.title=group?'Drag group to combine':'Drag term to move';
    handle.ondragstart=e=>{e.stopPropagation();e.dataTransfer.setData(group?'application/x-atlas-group':'text/plain',id);
      e.dataTransfer.effectAllowed='move';};
    node.prepend(handle);
  }
  function dropTarget(node,id){
    node.ondragover=e=>{e.preventDefault();node.classList.add('drop-hover');};
    node.ondragleave=()=>node.classList.remove('drop-hover');
    node.ondrop=e=>{
      e.preventDefault();node.classList.remove('drop-hover');
      const source=e.dataTransfer.getData('application/x-atlas-group');
      if(source&&source!==id){merge([source],id);return;}
      const card=e.dataTransfer.getData('text/plain');
      if(byId.has(card)){selected=id;change(move(state,card,id));}
    };
  }
  function evidence(c){
    const d=el('details',undefined,'match-evidence');
    d.append(el('summary',c.contexts.length+' full sentence'+(c.contexts.length===1?'':'s')));
    let loaded=0;
    function more(){
      const end=Math.min(loaded+20,c.contexts.length);
      for(;loaded<end;loaded++){
        const r=c.contexts[loaded],box=el('div',undefined,'sentence');
        const sentence=el('p'), text=String(r.context||''), form=String(r.form||'');
        let at=0, pos=form?text.indexOf(form):-1;
        while(pos>=0){
          sentence.append(document.createTextNode(text.slice(at,pos)),el('mark',form));
          at=pos+form.length;pos=text.indexOf(form,at);
        }
        sentence.append(document.createTextNode(text.slice(at)));
        box.append(sentence,el('small',[r.village,r.source,r.document,r.locator].filter(Boolean).join(' · ')));
        d.append(box);
      }
      if(loaded<c.contexts.length)d.append(button('Show more sentences',function(){
        this.remove();more();
      }));
    }
    d.addEventListener('toggle',()=>{if(d.open&&!loaded&&c.contexts.length)more();});
    if(!c.contexts.length)d.append(el('p','No corpus sentences in this public record.'));
    for(const s of c.sources||[])d.append(el('small',[s.source_id,s.locator,s.review_ref].filter(Boolean).join(' · ')));
    return d;
  }
  function termCard(c,g,focus=false){
    const card=el('article',undefined,'term-card');draggable(card,c.id);
    card.append(el('strong',c.form),el('small',c.lang));
    const gloss=[c.sense,c.hu&&c.hu!==c.form?c.hu:'',c.ro].filter(Boolean).join(' · ');
    card.append(el('p',gloss||'Meaning unverified'));
    if(focus){
      const actions=el('div',undefined,'term-actions');
      if(g.canonical===c.id)actions.append(el('span','Canonical','match-tag'));
      else actions.append(button('Set canonical',()=>setGroup(g.id,x=>{x.canonical=c.id;x.approved=false;})));
      if(g.members.length>1)actions.append(button('Separate term',()=>split(c.id)));
      card.append(actions);
    }
    card.append(evidence(c));return card;
  }
  function title(g){return byId.get(g.canonical)?.form||'Group';}
  function render(){
    const q=norm($('matchQuery').value);
    const list=state.groups.filter(g=>!q||g.members.some(id=>{
      const c=byId.get(id);
      return norm([c.form,c.sense,c.hu,c.ro,...c.contexts.map(r=>r.context)].join(' ')).includes(q);
    }));
    const pages=Math.max(1,Math.ceil(list.length/25));page=Math.min(page,pages-1);
    $('matchGroups').replaceChildren();
    for(const g of list.slice(page*25,page*25+25)){
      const card=el('div',undefined,'group-row'+(selected===g.id?' chosen':''));
      const b=button(title(g),()=>select(g.id));
      card.append(b,el('small',g.members.length+' term'+(g.members.length===1?'':'s')+(g.approved?' · Approved':'')));
      if(g.id!==selected&&selected){
        const add=button('Add',()=>merge([g.id],selected));add.title='Combine with selected group';
        card.append(add);
      }
      draggable(card,g.id,true);dropTarget(card,g.id);$('matchGroups').append(card);
    }
    if(!list.length)$('matchGroups').append(el('p','No matching terms.'));
    $('matchPage').textContent=(page+1)+' / '+pages;
    $('matchPrev').disabled=page===0;$('matchNext').disabled=page>=pages-1;
    $('matchUndo').disabled=!history.length;$('matchRedo').disabled=!future.length;
    const g=state.groups.find(x=>x.id===selected)||state.groups[0];selected=g?.id;
    const focus=$('matchFocus'),suggest=$('matchSuggestions');focus.replaceChildren();suggest.replaceChildren();
    if(!g)return;
    dropTarget(focus,g.id);
    focus.append(el('p','Drop another term here to combine groups.','hint'));
    for(const id of g.members)focus.append(termCard(byId.get(id),g,true));
    focus.append(button(g.approved?'Approved · Reopen':'Approve group',()=>setGroup(g.id,x=>{x.approved=!x.approved;})));
    const matches=suggestions(g,state,cards,feat);
    const checked=new Set();
    const combineSelected=button('Combine selected groups',()=>merge([...checked],g.id));
    combineSelected.disabled=true;suggest.append(combineSelected);
    for(const hit of matches){
      const other=hit.group,box=el('article',undefined,'term-card');
      const label=el('label',undefined,'match-choice'),check=el('input');check.type='checkbox';
      check.onchange=()=>{if(check.checked)checked.add(other.id);else checked.delete(other.id);
        combineSelected.disabled=!checked.size;};
      label.append(check,el('strong',title(other)));box.append(label,
        el('small',hit.reasons.join(' · ')+' · rank '+Math.round(hit.score*100)));
      const detail=el('details');detail.append(el('summary','Inspect terms and sentences'));
      for(const id of other.members)detail.append(termCard(byId.get(id),other));
      box.append(detail,button('Combine',()=>merge([other.id],g.id)),
        button('Dismiss match',()=>reject(g.canonical,other.canonical)));
      draggable(box,other.id,true);suggest.append(box);
    }
    if(!matches.length)suggest.append(el('p','No further suggestions.'));
    if(state.rejected.length){
      const dismissed=el('details');dismissed.append(el('summary','Dismissed matches'));
      for(const key of state.rejected){
        const [a,b]=JSON.parse(key);
        dismissed.append(button(byId.get(a).form+' / '+byId.get(b).form+' · Restore',()=>{
          const next=structuredClone(state);next.rejected=next.rejected.filter(x=>x!==key);change(next);
        }));
      }
      suggest.append(dismissed);
    }
  }
  $('matchQuery').oninput=()=>{page=0;render();};
  $('matchPrev').onclick=()=>{page--;render();};$('matchNext').onclick=()=>{page++;render();};
  $('matchUndo').onclick=()=>{if(history.length){future.push(state);state=history.pop();render();save();}};
  $('matchRedo').onclick=()=>{if(future.length){history.push(state);state=future.pop();render();save();}};
  $('matchExport').onclick=()=>{
    const approved=state.groups.filter(g=>g.approved).map(g=>({canonical:byId.get(g.canonical).form,
      members:g.members.map(id=>({id,form:byId.get(id).form,language:byId.get(id).lang}))}));
    const url=URL.createObjectURL(new Blob([JSON.stringify({board:state,approved},null,2)],{type:'application/json'}));
    const a=el('a');a.href=url;a.download='lexical-review.json';a.click();URL.revokeObjectURL(url);
  };
  $('matchImport').onchange=async e=>{
    try{const parsed=JSON.parse(await e.target.files[0].text());const next=parsed.board||parsed;
      if(!validate(next,cards))throw Error();change(next);}
    catch{notice('This review does not match the current inventory.');}
    e.target.value='';
  };
  notice(local?'Local review · Changes are saved on this computer.':
    'Public inventory · Changes stay in this browser session. Export to keep a copy.');
  render();
  if(mode.mode==='public'&&!connection&&location.pathname.includes('/lab/lexicon/')){
    $('matchConnection').hidden=false;
    $('matchConnect').onclick=async()=>{
      try{
        const bridge=await import('../console/bridge.js');
        if(bridge.isLocal)$('matchTokenLabel').hidden=true;
        await bridge.connect($('matchToken').value||bridge.savedPairing());
        const payload=await bridge.request('/api/lexical-matcher');
        $('matchToken').value='';$('matchDisconnect').hidden=false;
        $('matchConnect').hidden=true;$('matchTokenLabel').hidden=true;
        await start({bridge,payload});
      }catch(e){notice(e.message||'Could not connect to the local console.');}
    };
    $('matchDisconnect').onclick=()=>location.reload();
  }
}
if(typeof document!=='undefined'&&$('matchGroups'))start().catch(e=>{
  $('matchNotice').textContent='Matcher could not load: '+e.message;
});
