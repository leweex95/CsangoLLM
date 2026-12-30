import { groups, render, validateHistory } from './monitor.js';

const fixture = new URLSearchParams(location.search).get('fixture') === '1';
const kind = fixture ? 'fixture' : 'real';
const result = document.querySelector('#results');
const select = document.querySelector('#group');
document.querySelector('#mode').textContent = fixture ? 'Synthetic example · simulated measurements' : 'Recorded aggregate results';
try {
  const response = await fetch(fixture ? './fixture.json' : './runs.json');
  if (!response.ok) throw new Error('Unavailable');
  const history = validateHistory(await response.json(), kind);
  const options = groups(history);
  for (const key of options) {
    const option = document.createElement('option');
    option.value = key;
    const [model, dataset, split, manifest, config, n] = JSON.parse(key);
    option.textContent = [model, dataset, split, manifest.slice(0, 8), config.slice(0, 8), 'N=' + n].join(' · ');
    select.append(option);
  }
  if (options.length) {
    select.disabled = false;
    select.value = options.at(-1);
  }
  const update = () => { result.innerHTML = render(history, kind, select.value || undefined); };
  select.addEventListener('change', update);
  update();
} catch {
  result.textContent = 'Aggregate receipts are unavailable or could not be validated.';
}
