import test from 'node:test';
import assert from 'node:assert/strict';
import {status,distinctForms,metrics,filterEntries,dateLabel,timelineBucket} from './dashboard.mjs';
function entry(overrides={}){return {lemma:'ár',sense:'fixture',pos:'noun',domain:'general',dates:[],attested:[],synthetic:[],...overrides};}
test('distinct spelling counts, not locality count or synthetic form',()=>{
  const forms=[{form:'abc',settlement:'A'},{form:'abc',settlement:'B'}];
  assert.equal(status(entry({attested:forms})),'one');
  const many=entry({attested:[...forms,{form:'ábc',settlement:'A'}],synthetic:[{form:'x',romanian:'y'}]});
  assert.equal(distinctForms(many).length,2);
  assert.equal(status(many),'many');assert.equal(metrics([many]).proposals,1);
  assert.equal(status(entry({synthetic:[{form:'x'}]})),'synthetic');
  assert.equal(status(entry()),'unmapped');
});
test('preserves unknown, qualified bounds and sense scope',()=>{
  const d={date_type:'attestation',scope:'sense',lower:1300,upper:1300,qualifier:'exact'};
  assert.equal(timelineBucket(entry({dates:[d]})),'13c');
  for(const x of [{...d,scope:'headword'},{...d,date_type:'estimate'},{...d,lower:1299,upper:1301},{...d,qualifier:'approximate'}]){
    assert.equal(timelineBucket(entry({dates:[x]})),'Unknown / imprecise');
  }
  assert.equal(dateLabel({lower:null,upper:1500,qualifier:'before'}),'Before 1500');
});
test('search, filtering, accent identity and unique headwords',()=>{
  const item=entry({attested:[{form:'abc',settlement:'A'}]});
  assert.deepEqual(filterEntries([item],{query:'ÁR',status:'one',village:'A'}),[item]);
  assert.deepEqual(filterEntries([item],{query:'ar'}),[]);
  assert.deepEqual(filterEntries([item],{date:'known'}),[]);
  assert.equal(metrics([item,entry({sense:'another sense'})]).headwords,1);
});
