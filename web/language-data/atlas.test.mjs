import test from 'node:test';
import assert from 'node:assert/strict';
import {edit,summarize} from './atlas.mjs';
import {cardsFrom,combine,features,initial,move,pair,rank,separate,validate} from './atlas-match.mjs';

test('spelling distance and document adjusted frequencies',()=>{
  assert.equal(edit('abc','adc'),1);
  const rows=[
    {form:'a',village:'x',source:'s',document:'1'},
    {form:'a',village:'x',source:'s',document:'1'},
    {form:'á',village:'y',source:'s',document:'2'}
  ];
  const {variants}=summarize(rows);
  assert.equal(variants[0].raw,2/3);
  assert.equal(variants[0].adjusted,0.5);
  assert.equal(summarize(rows.slice(0,2)).best.form,'a');
});

test('review operations preserve every card and support reversible separation',()=>{
  const cards=cardsFrom({entries:[
    {id:'a',variants:[{form:'one'}],observations:[],sense:'water'},
    {id:'b',variants:[{form:'two'}],observations:[],sense:'water'},
    {id:'c',variants:[{form:'three'}],observations:[],sense:'fire'}
  ]},true);
  const base=initial(cards);
  const merged=combine(base,['g:b','g:c'],'g:a');
  assert.equal(merged.groups.length,1);
  const split=separate(merged,'c::three');
  assert.equal(split.groups.length,2);
  const moved=move(split,'b::two',split.groups[1].id);
  assert.ok(validate(moved,cards));
  assert.equal(base.groups.length,3);
  assert.ok(rank(cards[0],cards[1],features(cards)).score>rank(cards[0],cards[2],features(cards)).score);
  moved.rejected.push(pair(cards[0].id,cards[2].id));
  assert.ok(validate(moved,cards));
  moved.groups[0].members.push('unknown');
  assert.equal(validate(moved,cards),false);
});
