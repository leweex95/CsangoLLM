import test from 'node:test';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {prepare,classify,distribution,statsAt,filterEntries,sortEntries,dateLabel,bounds,
  firstDate,hasRomanian,clampYear,mappingStatus} from './dashboard.mjs';
import {fixture} from './fixture.mjs';
const date=(lower,upper=lower,qualifier='exact',extra={})=>({lower,upper,qualifier,
  scope:'sense',date_type:'attestation',confidence:'high',...extra});
const row=(id,dates=[],romanian=[])=>({id,lemma:'ár',sense:'price',pos:'noun',dates,romanian,
  attested:[],synthetic:[],inventory_source:'s'});
const ro=(confidence='high',evidence='documented')=>({form:'preț',confidence,evidence});
test('inclusive cutoff, ranges and exclusive open bounds',()=>{
  const [exact,range,before,after,approx]=prepare([
    row('a',[date(1500)], [ro()]),row('b',[date(1490,1510,'range')],[ro()]),
    row('c',[date(null,1500,'before')]),row('d',[date(1500,null,'after')],[ro()]),
    row('e',[date(1490,1510,'approximate')],[ro()])]);
  assert.equal(classify(exact,1499),'substituted');assert.equal(classify(exact,1500),'retained');
  assert.equal(classify(range,1489),'substituted');assert.equal(classify(range,1490),'uncertain');
  assert.equal(classify(range,1510),'retained');
  assert.equal(classify(before,1498),'uncertain');assert.equal(classify(before,1499),'retained');
  assert.equal(classify(after,1500),'substituted');assert.equal(classify(after,1501),'uncertain');
  assert.equal(classify(approx,2000),'uncertain');
  assert.equal(dateLabel(date(null,1500,'before')),'Before 1500');
  assert.deepEqual(bounds(date(1500,null,'after')),[1501,Infinity]);
  assert.equal(clampYear(500),900);
});
test('missing sense evidence, low confidence and proposals cannot silently resolve',()=>{
  const [head,low,unknown,proposal]=prepare([
    row('a',[date(1200,1200,'exact',{scope:'headword'})],[ro()]),
    row('b',[date(1200,1200,'exact',{confidence:'low'})],[ro()]),
    row('c',[date(1200,1200,'exact',{confidence:undefined})],[ro()]),
    row('d',[date(1900)],[ro('low'),ro('high','synthetic')])]);
  for(const x of [head,low,unknown])assert.equal(classify(x,1500),'uncertain');
  assert.equal(classify(proposal,1500),'missing');
  assert.equal(hasRomanian({romanian:[ro('high','synthetic')]}),false);
  assert.equal(firstDate(row('e',[date(1300),date(1400)])).interval[1],1300);
});
test('distribution equals per-record classification at boundaries',()=>{
  const entries=prepare(fixture().entries),dist=distribution(entries,2026);
  for(const y of [900,1050,1200,1480,1499,1500,1550,1800,2026]){
    const expected={retained:0,substituted:0,missing:0,uncertain:0};
    for(const e of entries)expected[classify(e,y)]++;
    const s=statsAt(dist,y);for(const k of Object.keys(expected))assert.equal(s[k],expected[k]);
    assert.equal(s.total,entries.length);assert.equal(s.resolved,s.retained+s.substituted);
  }
  assert.equal(statsAt(distribution([],2026),1500).hungarianShare,null);
});
test('sense IDs, search, filters, sorting and independent mappings',()=>{
  const entries=prepare(fixture().entries);
  assert.equal(filterEntries(entries,{query:'levél'}).length,2);
  assert.equal(filterEntries(entries,{query:'level'}).length,0);
  assert.equal(filterEntries(entries,{mapping:'documented'}).length,1);
  assert.ok(filterEntries(entries,{from:1480,to:1550}).some(e=>e.lemma==='óra'));
  assert.equal(mappingStatus(entries[0]),'documented');
  // An open upper bound sorts before finite lower bounds.
  assert.equal(sortEntries(entries,'date')[0].lemma,'jel');
  assert.throws(()=>prepare([row('a'),row('a')]));
});
test('100,000 sense preparation and distribution',t=>{
  const start=performance.now();
  const raw=Array.from({length:100000},(_,i)=>row(String(i),[date(1000+i%1000)],i%2?[ro()]:[]));
  const entries=prepare(raw),dist=distribution(entries);
  assert.equal(statsAt(dist,1500).total,100000);
  assert.equal(filterEntries(entries,{query:'ár'}).length,100000);
  t.diagnostic('100,000 synthetic senses: '+(performance.now()-start).toFixed(0)+' ms');
});
