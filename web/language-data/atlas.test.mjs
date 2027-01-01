import test from 'node:test';
import assert from 'node:assert/strict';
import {edit,summarize} from './atlas.mjs';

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
