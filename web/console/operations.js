import {connect, disconnect, health, isLocal, localPairing, request, savedPairing} from './bridge.js';

const view = new URLSearchParams(location.search).get('view') || 'models';
const titles = {
  models: ['Model registry', 'Local champion, diagnostics and service health.'],
  training: ['Training control', 'Configure and start private local training.'],
  data: ['Data monitoring', 'Collection coverage, frozen partitions and dataset releases.'],
  annotations: ['Annotation', 'Review training proposals and save revisions to the local workspace.'],
  prelabels: ['Prelabels', 'Inspect validation proposals without opening sealed test data.']
};
const root = document.querySelector('#content');
const box = document.querySelector('#connection');
const notice = document.querySelector('#notice');
const [title, description] = titles[view] || titles.models;
document.querySelector('#title').textContent = title;
document.querySelector('#description').textContent = description;
function el(tag, text = '') { const node = document.createElement(tag); node.textContent = text; return node; }
function message(text) { notice.textContent = text; }
function button(text, fn) {
  const b = el('button', text); b.type = 'button'; b.onclick = fn; return b;
}
function cards(title, counts) {
  root.append(el('h2', title));
  if (!counts) { root.append(el('p', 'Unavailable')); return; }
  const group = el('section'); group.className = 'cards';
  for (const [label, value] of Object.entries(counts)) {
    const card = el('article'); card.append(el('span', label), el('strong', String(value))); group.append(card);
  }
  root.append(group);
}
function profile(p) {
  cards('Collection coverage', {Utterances: p.utterances, Words: p.words, 'Median words': p.median_words});
  const table = el('table'); const heading = el('tr');
  for (const name of ['Location', 'Utterances', 'Words']) heading.append(el('th', name));
  table.append(heading);
  for (const place of p.settlements || []) {
    const row = el('tr');
    for (const value of [place.name, place.utterances, place.words]) row.append(el('td', String(value)));
    table.append(row);
  }
  root.append(table, el('p', p.word_method || 'Counts cover the acquired layer only.'));
  if (p.annotation) {
    cards('Annotation status', {Reviewed: p.annotation.reviewed, Total: p.annotation.total,
      'Training queue': p.annotation.training_queue});
    root.append(el('p', 'Last revision · ' + (p.annotation.last_revised || 'No revision recorded')));
    cards('Quality tags', p.annotation.tags);
  }
}
function dataView(s, p) {
  if (p) profile(p);
  cards('Paired snapshot · ' + (s.snapshot_version || 'unversioned'), s.snapshot_counts);
  root.append(el('p', s.current_official ? 'Official local release verified.' : 'No matching official release receipt.'));
  cards('Frozen source allocation', s.frozen_source_allocation);
  root.append(el('p', 'Source allocation includes records without paired labels. Test examples remain sealed.'));
  root.append(el('h2', 'Official releases'));
  if (!s.official_versions?.length) root.append(el('p', 'No release receipts recorded.'));
  for (const release of s.official_versions || []) cards(release.version, release.counts);
  const a = el('a', 'Explore partition summaries'); a.href = '../monitor/partitions.html'; root.append(a);
}
function modelsView(s) {
  cards('Service health', {MLflow: s.mlflow ? 'Connected' : 'Unavailable', Serving: s.serving || 'Unavailable'});
  root.append(el('p', s.champion ? 'Champion · ' + s.champion : 'No local champion registered.'));
  if (s.mlflow) {
    const registry = el('a', 'Open local MLflow registry');
    registry.href = 'http://127.0.0.1:5000'; registry.target = '_blank'; registry.rel = 'noopener';
    root.append(registry);
  }
  root.append(el('h2', 'Registered diagnostics'));
  for (const d of s.diagnostic_versions || []) root.append(el('p', d.model + ' · version ' + d.version + ' · unvalidated'));
  if (!s.diagnostic_versions?.length) root.append(el('p', 'No diagnostic versions recorded.'));
}
function trainingView(s) {
  if (!s.models) { root.append(el('p', 'Connect to configure training.')); return; }
  const form = el('form'); form.className = 'panel editor';
  const selected = new Set((s.training_settings?.models || s.defaults.join(',')).split(','));
  for (const model of s.models) {
    const label = el('label', ' ' + model);
    const input = el('input'); input.type = 'checkbox'; input.value = model;
    input.checked = selected.has(model); input.disabled = s.defaults.includes(model);
    label.prepend(input); form.append(label);
  }
  const backend = el('select'); backend.setAttribute('aria-label', 'Training backend');
  for (const [value, name] of [['local', 'Local GPU'], ['kaggle', 'Private Kaggle GPU']]) {
    const option = el('option', name); option.value = value; backend.append(option);
  }
  backend.value = s.training_settings?.backend || 'local';
  form.append(backend, el('p', 'Kaggle sends training and validation pairs to the private dataset. Test data stays sealed.'));
  const choices = () => ({models: [...form.querySelectorAll('input:checked')].map(i => i.value).join(','), backend: backend.value});
  const start = el('button', 'Start training'); start.type = 'submit';
  start.disabled = !s.configured || s.job?.running;
  const save = button('Save training settings', async () => {
    save.disabled = true;
    try { await request('/api/training-settings', choices()); message('Training settings saved.'); }
    catch (e) { message(e.message); } finally { save.disabled = false; }
  });
  form.append(start, save, el('p', s.job?.running ? 'Training is running.' : ''));
  form.onsubmit = async e => {
    e.preventDefault(); start.disabled = true;
    try { await request('/api/train', choices()); message('Training queued.'); }
    catch (error) { message(error.message); start.disabled = false; }
  };
  root.append(form);
}
function prelabelView(data) {
  root.append(el('p', 'Machine proposals remain weak labels. Test examples stay sealed.'));
  cards('Coverage', {Validation: data.validation.count, Test: data.test.count});
  root.append(el('h2', 'Validation proposals'));
  const search = el('input'); search.placeholder = 'Search validation'; search.setAttribute('aria-label', 'Search validation');
  const list = el('section'); root.append(search, list);
  function show() {
    list.replaceChildren();
    for (const row of data.validation.entries || []) {
      if (!(row.source + ' ' + (row.translation || '')).toLowerCase().includes(search.value.toLowerCase())) continue;
      const item = el('article'); item.className = 'panel';
      item.append(el('strong', row.source), el('p', row.translation || 'No translation'),
        el('small', row.uncertain ? 'Uncertain · machine proposal' : 'Machine proposal'));
      list.append(item);
    }
  }
  search.oninput = show; show();
}
const tags = ['romanian', 'non_original', 'low_value', 'unintelligible', 'auto_labeled'];
function annotations(data) {
  const rows = data.lexicon || [], entries = data.entries || {}, drafts = new Map();
  root.append(el('p', 'Private training entries only. Validation and test partitions are not editable here.'));
  const search = el('input'); search.placeholder = 'Search training entries'; search.setAttribute('aria-label', 'Search entries');
  const select = el('select'); select.setAttribute('aria-label', 'Select entry');
  const editor = el('section'); editor.className = 'panel editor';
  const releasePanel = el('section'); releasePanel.className = 'panel editor';
  const version = el('input'); version.placeholder = 'v1.2.0';
  version.setAttribute('aria-label', 'New private dataset version');
  const release = button('Create private dataset release', async () => {
    if (drafts.size || !/^v\d+\.\d+\.\d+$/.test(version.value.trim())) {
      message('Save revisions first and enter a version such as v1.2.0.'); return;
    }
    release.disabled = true;
    try {
      const result = await request('/api/datasets/release-annotations', {version: version.value.trim()});
      message('Private release created · ' + (result.version || version.value.trim()) + '.');
      version.value = '';
    } catch (e) {
      message(e.message + ' Changed translations may require a sealed fingerprint check.');
    } finally { release.disabled = Boolean(drafts.size); }
  });
  releasePanel.append(el('h2', 'Versioned private release'),
    el('p', 'Uses the pinned release and preserves sealed partitions. New translation strings may require a sealed fingerprint check.'),
    version, release);
  const save = button('Save revisions locally', async () => {
    if (!drafts.size) return;
    save.disabled = true;
    try {
      const result = await request('/api/atlas/save', {changes: [...drafts.values()]});
      message('Saved local version ' + result.version + '.');
      const fresh = await request('/api/atlas'); root.replaceChildren(); annotations(fresh);
    } catch (e) { message(e.message); save.disabled = !drafts.size; }
  });
  save.disabled = true;
  function current(id) {
    const original = entries[id] || {};
    return drafts.get(id) || {id, revision: original.revision || 0, translation: original.translation || '',
      status: original.status || 'pending', tags: [...(original.tags || [])]};
  }
  function change(id, values) {
    drafts.set(id, {...current(id), ...values}); save.disabled = false; release.disabled = true;
    message(drafts.size + ' unsaved revisions.');
  }
  function edit() {
    editor.replaceChildren();
    const row = rows.find(r => r.id === select.value);
    if (!row) return;
    const value = current(row.id);
    editor.append(el('h2', row.source), el('p', 'Last revised · ' + (entries[row.id]?.updated_at || 'No revision recorded')));
    const label = el('label', 'Hungarian translation'); const input = el('textarea');
    input.maxLength = 500; input.value = value.translation; input.oninput = () => change(row.id, {translation: input.value});
    label.append(input); editor.append(label);
    const choices = el('div'); choices.className = 'tags';
    for (const tag of tags) {
      const b = button(tag.replaceAll('_', ' '), () => {
        const set = new Set(current(row.id).tags); set.has(tag) ? set.delete(tag) : set.add(tag);
        change(row.id, {tags: [...set]}); b.setAttribute('aria-pressed', String(set.has(tag)));
      });
      b.setAttribute('aria-pressed', String(value.tags.includes(tag))); choices.append(b);
    }
    editor.append(choices);
    const reviewed = button(value.status === 'reviewed' ? 'Reviewed ✓' : 'Mark reviewed', () => {
      const status = current(row.id).status === 'reviewed' ? 'pending' : 'reviewed';
      change(row.id, {status}); reviewed.textContent = status === 'reviewed' ? 'Reviewed ✓' : 'Mark reviewed';
    });
    editor.append(reviewed);
  }
  function options() {
    const prior = select.value; select.replaceChildren();
    for (const row of rows.filter(r => (r.source + ' ' + current(r.id).translation).toLowerCase().includes(search.value.toLowerCase()))) {
      const option = el('option', row.source); option.value = row.id; select.append(option);
    }
    if ([...select.options].some(o => o.value === prior)) select.value = prior;
    edit();
  }
  search.oninput = options; select.onchange = edit;
  root.append(search, select, editor, save, releasePanel); options();
}
async function render(status) {
  root.replaceChildren();
  try {
    if (view === 'data') dataView(status, await request('/api/profile'));
    else if (view === 'annotations') annotations(await request('/api/atlas'));
    else if (view === 'prelabels') prelabelView(await request('/api/prelabels'));
    else if (view === 'training') trainingView(status);
    else modelsView(status);
  } catch (e) { root.append(el('p', e.message)); }
}
async function offline() {
  root.replaceChildren();
  if (view === 'annotations' || view === 'prelabels') {
    root.append(el('p', 'Connect to the local console to access private entries.')); return;
  }
  try {
    const [s, p] = await Promise.all(['./public-status.json', './data-profile.json'].map(async path => {
      const r = await fetch(path); if (!r.ok) throw Error(); return r.json();
    }));
    root.append(el('p', 'Published aggregate snapshot · ' + s.verified));
    if (view === 'data') dataView(s, p);
    else if (view === 'training') {
      root.append(el('p', 'Connect to the local console to control training.'));
      if (s.paired_selection) root.append(el('p', 'Last selection · ' + s.paired_selection.decision));
    } else {
      modelsView(s);
      try {
        const h = await health();
        if (h.mlflow) {
          const link = el('a', 'Open local MLflow registry ↗');
          link.href = 'http://127.0.0.1:5000'; link.target = '_blank'; link.rel = 'noopener noreferrer';
          root.append(link);
        }
      } catch { /* The public snapshot remains usable without the host PC. */ }
    }
  } catch { root.append(el('p', 'Published snapshot unavailable.')); }
}
function disconnected() {
  disconnect(); box.replaceChildren();
  if (isLocal) { box.append(el('p', 'Local console')); return; }
  box.append(el('strong', 'Connect local console'), el('p', 'Enter the session token from the console on this PC.'));
  const input = el('input'); input.type = 'password'; input.autocomplete = 'off'; input.placeholder = 'Session token';
  input.setAttribute('aria-label', 'Local session token');
  const action = button('Connect', async () => {
    action.disabled = true;
    try {
      const status = await connect(input.value); input.value = ''; connected(); await render(status); message('Local console connected.');
    } catch (e) { message(e.message); } finally { action.disabled = false; }
  });
  const link = el('a', 'Open local console'); link.href = 'http://127.0.0.1:18770/'; link.target = '_blank'; link.rel = 'noopener';
  box.append(input, action, link);
}
function connected() {
  box.replaceChildren(el('strong', 'Local console connected'));
  if (isLocal) {
    box.append(button('Copy pairing token', async () => {
      try { await navigator.clipboard.writeText(localPairing()); message('Pairing token copied.'); }
      catch { message('Clipboard unavailable. Open /api/session on the local console to copy the token.'); }
    }));
  } else {
    box.append(button('Disconnect', () => { disconnected(); message('Disconnected.'); offline(); }));
  }
}
if (isLocal) {
  try { const status = await connect(); connected(); await render(status); }
  catch (e) { disconnected(); message(e.message); await offline(); }
} else {
  const saved = savedPairing();
  if (saved) {
    try { const status = await connect(saved); connected(); await render(status); }
    catch (e) { disconnected(); message(e.message); await offline(); }
  } else { disconnected(); await offline(); }
}
