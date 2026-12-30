const view = new URLSearchParams(location.search).get('view') || 'models';
const local = ['127.0.0.1','localhost'].includes(location.hostname);
const root = document.querySelector('#content');
const descriptions = {
  models: ['Model registry','Versioned local champions and registry availability.'],
  training: ['Training control','Select candidate models for the next private training run.'],
  data: ['Dataset releases','Compare labeled snapshot coverage with official local releases.']
};
const [title, description] = descriptions[view] || descriptions.models;
document.querySelector('#title').textContent = title;
document.querySelector('#description').textContent = description;
function element(tag, text) { const e=document.createElement(tag); e.textContent=text; return e; }
function splitChart(parent, title, counts) {
  parent.append(element('h2',title));
  if(!counts) { parent.append(element('p','Unavailable')); return; }
  const chart=element('section','');
  chart.className='cards';
  const max=Math.max(1,...Object.values(counts));
  const detail=element('p','Select a split to inspect its coverage.');
  detail.setAttribute('aria-live','polite');
  for(const [split,count] of Object.entries(counts)) {
    const card=element('article','');
    const button=element('button',split+' · '+count);
    button.type='button';
    const bar=document.createElement('progress');
    bar.max=max; bar.value=count; bar.setAttribute('aria-label',split+' count');
    button.onclick=()=>{
      for(const b of chart.querySelectorAll('button')) b.setAttribute('aria-pressed',String(b===button));
      detail.textContent=split+' · '+count+' records'+(split==='test'?' · held out from training and selection.':'.');
    };
    button.setAttribute('aria-pressed','false');
    card.append(button,bar); chart.append(card);
  }
  parent.append(chart,detail);
}
async function post(path, body) {
  const session = await (await fetch('/api/session')).json();
  const response = await fetch(path,{method:'POST',headers:{'Content-Type':'application/json',
    'X-Console-Token':session.token},body:JSON.stringify(body)});
  if (!response.ok) throw Error('Request rejected. Check local configuration.');
  return response.json();
}
async function render() {
  root.replaceChildren();
  if (!local) {
    try {
      const response=await fetch('public-status.json');
      if(!response.ok) throw Error('Unavailable');
      const s=await response.json();
      root.append(element('p','Public aggregate snapshot · '+s.verified));
      if(view==='data') {
        splitChart(root,'Paired snapshot · '+s.snapshot_version,s.snapshot_counts);
        root.append(element('p',s.current_official ? 'Official release verified.' : 'No matching official release receipt.'));
        splitChart(root,'Frozen source allocation',s.frozen_source_allocation);
        root.append(element('p','Source allocation includes records without paired labels.'));
        root.append(element('h2','Official releases'));
        if(!s.official_versions.length) root.append(element('p','No official release receipts recorded.'));
        for(const release of s.official_versions) splitChart(root,release.version,release.counts);
      } else if(view==='training') {
        root.append(element('p','Default model: qwen17. Optional: qwen4.'));
        root.append(element('h2','Synthetic GPU smoke runs'));
        for(const m of s.gpu_smoke) root.append(element('p',m.model+' · '+m.seconds+' s · similarity '+m.similarity));
        root.append(element('p','Synthetic Hungarian paraphrases. These scores do not measure Csángó translation.'));
      } else root.append(element('p','The private local console connects to the MLflow registry.'));
      root.append(element('p','Live operations are available in the private local console.'));
    } catch { root.append(element('p','Public aggregate snapshot unavailable.')); }
    return;
  }
  try {
    const r=await fetch('/api/status',{cache:'no-store'});
    if(!r.ok) throw Error('Unavailable');
    const s=await r.json();
    if(view==='models') {
      root.append(element('p',s.mlflow ? 'MLflow connected' : 'MLflow unavailable'));
      if(s.mlflow) { const a=element('a','Open local MLflow registry'); a.href='http://127.0.0.1:5000'; a.target='_blank'; a.rel='noopener'; root.append(a); }
      root.append(element('p',s.champion ? 'Champion release · '+s.champion : 'No local champion registered.'));
      root.append(element('p','Registry mirror · '+s.automation.registry));
      root.append(element('p','Local serving · '+s.serving));
    } else if(view==='data') {
      splitChart(root,'Current paired snapshot · '+(s.snapshot_version || 'unversioned'),s.snapshot_counts);
      root.append(element('p',s.current_official ? 'Current snapshot is an official local release.'
        : 'Current snapshot has no matching official release receipt.'));
      splitChart(root,'Frozen source allocation',s.frozen_source_allocation);
      root.append(element('p','Source allocation counts include unpaired records. '
        +'Training uses the paired snapshot shown above.'));
      root.append(element('p','Drift · '+s.automation.drift));
      root.append(element('h2','Official local releases'));
      if (!s.official_versions?.length) root.append(element('p','No official local releases recorded.'));
      for (const item of s.official_versions || []) root.append(element('p',item.version+' · '+
        Object.entries(item.counts).map(([k,v])=>k+' '+v).join(' · ')));
      const a=element('a','View frozen source allocation'); a.href='../monitor/partitions.html'; root.append(a);
    } else {
      root.append(element('p','Default qwen17 is always trained. qwen4 is optional.'));
      root.append(element('p','GitHub requests · '+s.automation.workflow));
      root.append(element('p','Selection uses paired validation chrF++ with grouped bootstrap and failure checks. '
        +'Human review remains useful for meaning and dialect quality.'));
      const form=element('form','');
      for(const model of s.models) {
        const label=element('label',' '+model+' ');
        const input=document.createElement('input'); input.type='checkbox'; input.value=model;
        input.checked=s.defaults.includes(model); input.disabled=input.checked;
        label.prepend(input); form.append(label,document.createElement('br'));
      }
      const button=element('button','Start private training'); button.type='submit';
      button.disabled=!s.configured || s.job.running;
      const status=element('p',s.job.running?'Training running':s.configured?'Ready':'Configure private pipeline first.');
      form.append(button,status);
      form.onsubmit=async e=>{
        e.preventDefault(); button.disabled=true;
        try { const models=[...form.querySelectorAll('input:checked')].map(i=>i.value).join(',');
          await post('/api/train',{models}); status.textContent='Training queued.'; }
        catch(error) { status.textContent=error.message; button.disabled=false; }
      };
      root.append(form);
    }
  } catch { root.append(element('p','Local console unavailable.')); }
}
render();
