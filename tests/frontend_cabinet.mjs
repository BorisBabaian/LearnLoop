import test from 'node:test';
import assert from 'node:assert/strict';
import {canAcceptAll,evidenceSegments,displayEscaped,finalizationProblem,suggestionGroups,criterionComparisons} from '../web/static/cabinet-core.mjs';

test('Python offsets preserve emoji, Cyrillic, newlines and repeated quotes safely',()=>{
 const text='😀 «Довод»\n«Довод» <script>bad()</script>';
 const evidence=[{quote:'«Довод»',offset_unit:'python_code_points',occurrences:[{start:2,end:9,exact_match:true},{start:10,end:17,exact_match:true}]}];
 const parts=evidenceSegments(text,evidence);
 assert.equal(parts.map(x=>x.text).join(''),text);
 assert.deepEqual(parts.filter(x=>x.highlighted).map(x=>x.text),['«Довод»','«Довод»']);
 for(const bad of [{...evidence[0],quote:'fabricated'},{...evidence[0],offset_unit:'utf16'},{...evidence[0],occurrences:[{start:2,end:999,exact_match:true}]}])assert.equal(evidenceSegments(text,[bad]).some(x=>x.highlighted),false);
 assert.equal(displayEscaped('&lt;img onerror=bad()&gt; &amp;lt;'),' <img onerror=bad()> &lt;'.trimStart());
});
test('Finalization guard requires complete human decision and correction reasons, manual mode works',()=>{
 const criteria=[{criterion:'a'},{criterion:'b'}],draft={scores:{a:2,b:3},feedback:'Human feedback',correction_reasons:{}};
 const run={primary:{criteria:[{criterion:'a',score:3},{criterion:'b',score:3}]}};
 assert.match(finalizationProblem(criteria,draft,run,true),/Explain/);
 assert.equal(finalizationProblem(criteria,{...draft,correction_reasons:{a:'My reason'}},run,true),null);
 assert.equal(finalizationProblem(criteria,draft,{primary:null},true),null);
 assert.match(finalizationProblem(criteria,{...draft,scores:{a:2}},null,true),/every criterion/);
 assert.match(finalizationProblem(criteria,{...draft,feedback:' '},null,true),/feedback/);
 assert.match(finalizationProblem(criteria,draft,null,false),/Confirm/);
 assert.match(finalizationProblem(criteria,{...draft,scores:{a:true,b:3}},null,true),/every criterion/);
});
test('Separate partial parts have no invented overall category and no duplicate primary',()=>{
 const primary={run_id:'r',criteria:[{criterion:'a',score:2}],grade_band:'Pass'};
 const groups=suggestionGroups({primary,components:{local_ml:{outcome:{accepted_result:primary}},llm:{outcome:{accepted_result:null},valid_parts:[{criterion:'b',score:3}]}}});
 assert.equal(groups.length,2);assert.equal(groups[0].grade,'Pass');assert.equal(groups[1].grade,null);
 assert.match(groups[1].title,/validated parts only/);
 const manual=suggestionGroups({primary:null,components:{llm:{outcome:{accepted_result:null},valid_parts:[{criterion:'b',score:3}]}}});
 assert.equal(manual.length,1);assert.equal(manual[0].grade,null);
});
test('criterion disagreement flags only an independent, valid comparative score',()=>{
 const primary={run_id:'p',criteria:[{criterion:'evidence',score:2},{criterion:'reasoning',score:3}]};
 const run={primary,components:{local_ml:{outcome:{accepted_result:primary}},llm:{outcome:{accepted_result:{run_id:'other',criteria:[{criterion:'evidence',score:4},{criterion:'reasoning',score:3}]}}}}};
 assert.deepEqual(criterionComparisons(run),{evidence:[{mode:'llm',score:4}]});
 assert.deepEqual(criterionComparisons({primary,components:{llm:{valid_parts:[{criterion:'evidence',score:null}]}}}),{});
 assert.deepEqual(criterionComparisons({primary:null}),{});
});
import {draftCommitted,pollDelay} from '../web/static/cabinet-core.mjs';
test('overlapping and adjacent verified quotes form one highlighted fragment',()=>{
 const text='Мама мыла раму 😀',ev=(quote,start,end)=>({quote,offset_unit:'python_code_points',occurrences:[{start,end,exact_match:true}]});
 const parts=evidenceSegments(text,[ev('Мама мыла',0,9),ev('мыла раму',5,14)]);
 assert.deepEqual(parts,[{text:'Мама мыла раму',highlighted:true},{text:' 😀',highlighted:false}]);
 assert.equal(parts.map(x=>x.text).join(''),text);
 assert.deepEqual(evidenceSegments('ab',[ev('a',0,1),ev('b',1,2)]),[{text:'ab',highlighted:true}]);
});
test('a lost save response is accepted only for the exact next revision and content',()=>{
 const sent={expected_revision:1,scores:{a:2,b:3},feedback:'Own text',correction_reasons:{a:'Why'}};
 const server={status:'draft',revision:2,scores:{b:3,a:2},feedback:'Own text',correction_reasons:{a:'Why'}};
 assert.equal(draftCommitted(server,sent),true);
 assert.equal(draftCommitted({...server,revision:3},sent),false);
 assert.equal(draftCommitted({...server,feedback:'Other tab'},sent),false);
 assert.equal(draftCommitted({...server,scores:{a:2,b:4}},sent),false);
 assert.equal(draftCommitted({...server,correction_reasons:{}},sent),false);
 assert.equal(draftCommitted({...server,status:'finalized'},sent),false);
 assert.equal(draftCommitted(null,sent),false);
});
test('status polling backs off after failures and never stops',()=>{
 assert.deepEqual([0,1,2,3,4,10].map(pollDelay),[1200,2000,4000,8000,15000,15000]);
});

test('accept all requires a successful complete set of valid scores',()=>{
 const criteria=[{criterion:'a'},{criterion:'b'}];
 const run={state:'succeeded',primary:{grade_band:'Pass',criteria:[{criterion:'a',score:2},{criterion:'b',score:3}]}};
 assert.equal(canAcceptAll(run,criteria),true);
 for(const scores of [[{criterion:'a',score:2}], [{criterion:'a',score:2},{criterion:'a',score:3}], [{criterion:'a',score:null},{criterion:'b',score:3}], [{criterion:'a',score:true},{criterion:'b',score:3}]])assert.equal(canAcceptAll({...run,primary:{...run.primary,criteria:scores}},criteria),false);
 assert.equal(canAcceptAll({...run,state:'needs_manual_review'},criteria),false);
 assert.equal(canAcceptAll(null,criteria),false);
});
