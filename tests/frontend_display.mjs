import test from 'node:test';
import assert from 'node:assert/strict';
import {cleanDisplayText,evidenceSegments} from '../web/static/cabinet-core.mjs';

test('display cleanup retains source-based quote highlighting',()=>{
 const source='😀 Довод; ответ.';
 const evidence=[{quote:'Довод;',offset_unit:'python_code_points',occurrences:[{start:2,end:8,exact_match:true}]}];
 const parts=evidenceSegments(source,evidence);
 assert.equal(parts.map(p=>cleanDisplayText(p.text)).join(''),' Довод, ответ.');
 assert.equal(cleanDisplayText(parts.find(p=>p.highlighted).text),'Довод,');
 assert.equal(source,'😀 Довод; ответ.');
 assert.equal(cleanDisplayText('👩‍💻 Проверка; готово'),' Проверка, готово');
});
