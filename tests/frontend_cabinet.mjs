import test from 'node:test';
import assert from 'node:assert/strict';
import {evidenceSegments,displayEscaped,finalizationProblem,suggestionGroups} from '../web/static/cabinet-core.mjs';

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
 assert.match(finalizationProblem(criteria,draft,run,true),/причины/);
 assert.equal(finalizationProblem(criteria,{...draft,correction_reasons:{a:'My reason'}},run,true),null);
 assert.equal(finalizationProblem(criteria,draft,{primary:null},true),null);
 assert.match(finalizationProblem(criteria,{...draft,scores:{a:2}},null,true),/каждому/);
 assert.match(finalizationProblem(criteria,{...draft,feedback:' '},null,true),/feedback/);
 assert.match(finalizationProblem(criteria,draft,null,false),/Подтвердите/);
 assert.match(finalizationProblem(criteria,{...draft,scores:{a:true,b:3}},null,true),/каждому/);
});
test('Separate partial parts have no invented overall category and no duplicate primary',()=>{
 const primary={run_id:'r',criteria:[{criterion:'a',score:2}],grade_band:'Pass'};
 const groups=suggestionGroups({primary,components:{local_ml:{outcome:{accepted_result:primary}},llm:{outcome:{accepted_result:null},valid_parts:[{criterion:'b',score:3}]}}});
 assert.equal(groups.length,2);assert.equal(groups[0].grade,'Pass');assert.equal(groups[1].grade,null);
 assert.match(groups[1].title,/только проверенные части/);
 const manual=suggestionGroups({primary:null,components:{llm:{outcome:{accepted_result:null},valid_parts:[{criterion:'b',score:3}]}}});
 assert.equal(manual.length,1);assert.equal(manual[0].grade,null);
});
