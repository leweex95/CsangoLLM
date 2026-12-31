// Verify the rendered explorer in Chrome at desktop and mobile widths.
import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {mkdtemp} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
const run=promisify(execFile);
const url=process.argv[2]||'http://127.0.0.1:8000/';
const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe';
for(const width of [1440,390]){
  const profile=await mkdtemp(join(tmpdir(),'csango-check-'));
  const {stdout}=await run(chrome,['--headless=new','--disable-gpu','--no-first-run',
    '--user-data-dir='+profile,'--window-size='+width+',900','--virtual-time-budget=5000',
    '--dump-dom',url],{timeout:45000,maxBuffer:16*1024*1024});
  assert.match(stdout,/id="results"><tr>/);
  assert.match(stdout,/id="modeLabel">Public inventory|id="modeLabel">Private local research/);
  assert.match(stdout,/id="summary">[0-9]/);
  assert.match(stdout,/id="year"[^>]*value="1500"/);
  console.log('Rendered explorer at width '+width+' · '+url);
}
