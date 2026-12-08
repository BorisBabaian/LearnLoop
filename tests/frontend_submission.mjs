import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {buildSubmission} from '../web/static/new-submission.mjs';
const example=JSON.parse(readFileSync(new URL('../web/static/synthetic-example.json',import.meta.url)));
test('authoring matches server fixture hashes including emoji and newlines',async()=>{
 const {input}=await buildSubmission(example);
 assert.equal(input.text,example.text);assert.equal(input.text_hash,example.text_hash);assert.equal(input.rubric_hash,example.rubric_hash);
 assert.equal('rubric_scores' in input,false);
});
test('authoring rejects incomplete or duplicate rubric and blank essays',async()=>{
 await assert.rejects(buildSubmission({...example,text:'  '}));
 await assert.rejects(buildSubmission({...example,criteria:example.criteria.slice(0,2)}));
 await assert.rejects(buildSubmission({...example,criteria:[example.criteria[0],example.criteria[0],example.criteria[1]]}));
 const value=structuredClone(example);value.criteria[0].descriptors[2].descriptor='';await assert.rejects(buildSubmission(value));
});

test('all catalog tasks build inputs without asking for scores or copying labels',async()=>{
 const catalog=JSON.parse(readFileSync(new URL('../web/static/demo-assignment-catalog.json',import.meta.url)));
 assert.equal(catalog.items.length,1);
 for(const a of catalog.items){
  const {input}=await buildSubmission({...a,submission_id:'Учебная работа',request_id:'catalog-test',text:'😀 Новый ответ\nБез архивных оценок.'});
  assert.equal(input.assignment_id,a.assignment_id);assert.equal(input.prompt,a.prompt);
  assert.deepEqual(input.criteria,a.criteria);assert.equal('rubric_scores' in input,false);assert.equal('grade_band' in input,false);
 }
});
