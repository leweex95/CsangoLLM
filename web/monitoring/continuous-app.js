import { renderContinuous } from './continuous.js';

const root = document.querySelector('#continuous');
const fixture = new URLSearchParams(location.search).get('fixture') === '1';
try {
  const response = await fetch(fixture ? './continuous-fixture.json' : './continuous.json',
    { cache: 'no-store' });
  if (!response.ok) throw new Error('Unavailable');
  root.innerHTML = (fixture ? '<p class="badge">Synthetic example</p>' : '')
    + renderContinuous(await response.json());
} catch {
  root.textContent = 'Improvement receipt unavailable or invalid.';
}
