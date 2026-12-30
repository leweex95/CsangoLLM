import { renderPartitions, validatePartitions } from './partitions.js';

const fixture = new URLSearchParams(location.search).get('fixture') === '1';
const kind = fixture ? 'fixture' : 'real';
const root = document.querySelector('#partition-results');
document.querySelector('#mode').textContent = fixture ? 'Synthetic example · simulated counts' : 'Recorded aggregate dataset';
let split = 'train', dimension = 'lengths';
try {
  const response = await fetch(fixture ? './partitions-fixture.json' : './partitions.json');
  if (!response.ok) throw new Error('Unavailable');
  const data = await response.json();
  if (data !== null) validatePartitions(data, kind);
  const draw = () => { root.innerHTML = renderPartitions(data, kind, split, dimension); };
  root.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button || !root.contains(button)) return;
    if (button.dataset.split) split = button.dataset.split;
    else if (button.dataset.dimension) dimension = button.dataset.dimension;
    else return;
    const attr = button.dataset.split ? 'split' : 'dimension';
    const value = button.dataset[attr];
    draw();
    root.querySelector('[data-' + attr + '="' + value + '"]')?.focus();
  });
  draw();
} catch {
  root.textContent = 'Dataset receipt is unavailable or failed aggregate validation.';
}
