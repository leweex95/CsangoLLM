import { render } from './dashboard.js';

const fixture = new URLSearchParams(location.search).get('fixture') === '1';
const results = document.querySelector('#results');
try {
  const response = await fetch(fixture ? './fixture.json' : './summaries.json');
  if (!response.ok) throw new Error('Unavailable');
  const data = await response.json();
  results.innerHTML = render(data, fixture ? 'fixture' : 'production');
} catch {
  results.textContent = 'Aggregate results are unavailable or could not be validated.';
}
