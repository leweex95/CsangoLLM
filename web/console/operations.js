const view = new URLSearchParams(location.search).get('view') || 'models';
const local = ['127.0.0.1','localhost'].includes(location.hostname);
const root = document.querySelector('#content');
const descriptions = {
  models: ['Model registry','Versioned local champions and registry availability.'],
  training: ['Training control','Select candidate models for the next private training run.'],
  prelabels: ['Private prelabels','Owner-directed acceptance of machine-proposed translations.'],
  data: ['Data monitoring','Inspect collection coverage, annotation revisions, frozen splits and official releases.']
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
function profileView(p) {
  root.append(element('h2','Collection coverage'));
  root.append(element('p',p.scope+' · verified '+p.verified));
  const cards=element('section',''); cards.className='cards';
  for (const [label,value] of [['Utterances',p.utterances],['Words',p.words],['Median words / utterance',p.median_words]]) {
    const card=element('article',''); card.append(element('span',label),element('strong',value.toLocaleString())); cards.append(card);
  }
  root.append(cards,element('h2','Collection locations'));
  const table=document.createElement('table');
  const head=document.createElement('tr'); for (const label of ['Location','Utterances','Words']) head.append(element('th',label));
  table.append(head);
  for(const s of p.settlements) { const row=document.createElement('tr');
    for(const v of [s.name,s.utterances,s.words]) row.append(element('td',String(v))); table.append(row); }
  root.append(table,element('p',p.word_method+'. Counts cover the acquired layer only.'));
  root.append(element('h2','Annotation status'));
  root.append(element('p',p.annotation.reviewed+' reviewed of '+p.annotation.total+' annotation entries · '+p.annotation.training_queue+' available in the training queue'));
  root.append(element('p','Last revision · '+(p.annotation.last_revised || 'No revision recorded')));
  const tags=element('section',''); tags.className='cards';
  for(const [key,n] of Object.entries(p.annotation.tags)) {
    const card=element('article',''); card.append(element('span',key.replaceAll('_',' ')),element('strong',String(n))); tags.append(card);
  }
  root.append(tags);
}
async function loadProfile() {
  const response=await fetch(local?'/api/profile':'data-profile.json',{cache:'no-store'});
  if(response.ok) profileView(await response.json());
  else root.append(element('p','Collection profile unavailable.'));
}
function healthProbe() {
  const status=element('p','Local service status has not been checked.'); status.setAttribute('role','status');
  const button=element('button','Check local MLflow connection'); button.type='button';
  button.onclick=async()=>{
    status.textContent='Checking local console…';
    try {const response=await fetch('http://127.0.0.1:18770/api/health',{signal:AbortSignal.timeout(4000)});
      if(!response.ok) throw Error(); const h=await response.json();
      status.textContent=h.mlflow?'Local console connected · MLflow healthy':'Local console connected · MLflow unavailable';
    } catch { status.textContent='Local console unreachable or browser access denied. Open http://127.0.0.1:18770/ on the host PC.'; }
  };
  root.append(button,status);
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
  if(view==='prelabels') {
    if(!local) { root.append(element('p','Open the local console to inspect private prelabels.')); return; }
    try {
      const response=await fetch('/api/prelabels',{cache:'no-store'});
      if(!response.ok) throw Error();
      const data=await response.json();
      root.append(element('p','Machine proposals remain weak labels. Test text stays sealed.'));
      splitChart(root,'Prelabel coverage',{validation:data.validation.count,test:data.test.count});
      root.append(element('p','Validation · '+data.validation.nonempty+' translations · '+data.validation.uncertain+' uncertain'));
      root.append(element('p','Test · '+data.test.nonempty+' translations · '+data.test.uncertain+' uncertain'));
      const search=document.createElement('input'); search.placeholder='Search validation';
      search.setAttribute('aria-label','Search validation proposals');
      const filter=document.createElement('select'); filter.setAttribute('aria-label','Filter proposals');
      for(const [value,name] of [['all','All proposals'],['uncertain','Uncertain'],['empty','Empty translation']]) {
        const option=element('option',name); option.value=value; filter.append(option);
      }
      const list=element('section','');
      function show() {
        list.replaceChildren();
        for(const row of data.validation.entries) {
          if(filter.value==='uncertain' && !row.uncertain || filter.value==='empty' && row.translation) continue;
          if(!(row.source+' '+row.translation).toLocaleLowerCase().includes(search.value.toLocaleLowerCase())) continue;
          const item=element('article',''); item.className='prelabel-card';
          item.append(element('strong',row.source),element('p',row.translation || 'No translation'),
            element('small',row.uncertain?'Uncertain · machine proposal':'Machine proposal'));
          list.append(item);
        }
      }
      search.oninput=show; filter.onchange=show;
      root.append(element('h2','Validation proposals'),search,filter,list); show();
    } catch { root.append(element('p','Private prelabel receipts unavailable.')); }
    return;
  }
  if (!local) {
    try {
      const response=await fetch('public-status.json');
      if(!response.ok) throw Error('Unavailable');
      const s=await response.json();
      root.append(element('p','Public aggregate snapshot · '+s.verified));
      if(view==='data') {
        await loadProfile();
        splitChart(root,'Paired snapshot · '+s.snapshot_version,s.snapshot_counts);
        root.append(element('p',s.current_official ? 'Official release verified.' : 'No matching official release receipt.'));
        splitChart(root,'Frozen source allocation',s.frozen_source_allocation);
        root.append(element('p','Source allocation includes records without paired labels.'));
        root.append(element('h2','Official releases'));
        if(!s.official_versions.length) root.append(element('p','No official release receipts recorded.'));
        for(const release of s.official_versions) splitChart(root,release.version,release.counts);
      } else if(view==='training') {
        root.append(element('p','Default model: qwen17. Optional: qwen4.'));
        if(s.paired_selection) {
          const run=s.paired_selection;
          root.append(element('h2','Paired GPU comparison'));
          root.append(element('p',run.validation+' weak validation pairs · '+run.groups+' connected group · baseline retained'));
          for(const m of run.candidates) root.append(element('p',m.model+' · '+m.seconds+' s · chrF++ delta '+m.chrf_delta));
          root.append(element('p','One group cannot support the grouped uncertainty interval. No champion was promoted.'));
        }
        root.append(element('h2','Private paired GPU diagnostics'));
        for(const m of s.paired_diagnostics || []) root.append(element('p',m.model+' · '+m.train+' training pairs · '+m.validation+' validation pairs · '+m.seconds+' s'));
        root.append(element('p','These runs are unvalidated and cannot select a champion.'));
        root.append(element('h2','Synthetic GPU smoke runs'));
        for(const m of s.gpu_smoke) root.append(element('p',m.model+' · '+m.seconds+' s · similarity '+m.similarity));
        root.append(element('p','Synthetic Hungarian paraphrases. These scores do not measure Csángó translation.'));
      } else { root.append(element('h2','MLflow connection')); healthProbe();
        root.append(element('h2','Last registered diagnostics'));
        for(const d of s.paired_diagnostics || []) root.append(element('p',d.model+' · diagnostic version '+d.registry_version+' · unvalidated'));
        root.append(element('p','Registry versions are stored on the host PC.')); }
      root.append(element('p','Live operations are available in the private local console.'));
    } catch { root.append(element('p','Public aggregate snapshot unavailable.')); }
    return;
  }
  try {
    const r=await fetch('/api/status',{cache:'no-store'});
    if(!r.ok) throw Error('Unavailable');
    const s=await r.json();
    if(view==='models') {
      root.append(element('h2','MLflow connection')); healthProbe();
      root.append(element('p',s.mlflow ? 'MLflow connected' : 'MLflow unavailable'));
      if(s.mlflow) { const a=element('a','Open local MLflow registry'); a.href='http://127.0.0.1:5000'; a.target='_blank'; a.rel='noopener'; root.append(a); }
      root.append(element('p',s.champion ? 'Champion release · '+s.champion : 'No local champion registered.'));
      root.append(element('h2','Private GPU diagnostics'));
      if(!s.diagnostic_versions?.length) root.append(element('p','No diagnostic versions registered.'));
      for(const d of s.diagnostic_versions || []) root.append(element('p',d.model+' · version '+d.version+' · unvalidated'));
      root.append(element('p','Registry mirror · '+s.automation.registry));
      root.append(element('p','Local serving · '+s.serving));
    } else if(view==='data') {
      await loadProfile();
      const review=element('a','Inspect private prelabels'); review.href=local?'operations.html?view=prelabels':'http://127.0.0.1:18770/lab/console/operations.html?view=prelabels';
      if(!local) { review.target='_blank'; review.rel='noopener'; }
      root.append(review);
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
      const selected=new Set((s.training_settings?.models || s.defaults.join(',')).split(','));
      for(const model of s.models) {
        const label=element('label',' '+model+' ');
        const input=document.createElement('input'); input.type='checkbox'; input.value=model;
        input.checked=selected.has(model); input.disabled=s.defaults.includes(model);
        label.prepend(input); form.append(label,document.createElement('br'));
      }
      const backendLabel=element('label','Training backend');
      const backend=document.createElement('select');
      for(const [value,name] of [['local','Local GPU'],['kaggle','Private Kaggle GPU']]) {
        const option=element('option',name); option.value=value; backend.append(option);
      }
      backend.value=s.training_settings?.backend || 'local';
      backendLabel.append(backend); form.append(backendLabel);
      const note=element('p','Local GPU keeps pairs on this PC. Kaggle uploads training and validation pairs to the private dataset.');
      form.append(note);
      const button=element('button','Start private training'); button.type='submit';
      button.disabled=!s.configured || s.job.running;
      const status=element('p',s.job.running?'Training running':s.configured?'Ready':'Paired validation is required to start training.');
      const settings=element('button','Save automatic training settings'); settings.type='button';
      const choices=()=>({models:[...form.querySelectorAll('input:checked')].map(i=>i.value).join(','),backend:backend.value});
      settings.onclick=async()=>{
        settings.disabled=true;
        try {await post('/api/training-settings',choices()); status.textContent='Automatic training settings saved.';}
        catch(error) {status.textContent=error.message;} finally {settings.disabled=false;}
      };
      form.append(button,settings,status);
      form.onsubmit=async e=>{
        e.preventDefault(); button.disabled=true;
        try { await post('/api/train',choices()); status.textContent='Training queued.'; }
        catch(error) { status.textContent=error.message; button.disabled=false; }
      };
      root.append(form);
    }
  } catch { root.append(element('p','Local console unavailable.')); }
}
render();
