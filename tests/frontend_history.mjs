import test from 'node:test';
import assert from 'node:assert/strict';
import {revisionChanges} from '../web/static/review-history.mjs';
const base={scores:{position:2,evidence:3},correction_reasons:{position:'Причина'},feedback:'Отзыв',status:'draft'};
test('history captures score changes, removals and cleared feedback without mutating revisions',()=>{
 const next={scores:{position:4},correction_reasons:{},feedback:'',status:'finalized'};
 const changes=revisionChanges(base,next);
 assert.deepEqual(changes.find(c=>c.criterion==='evidence'),{field:'scores',criterion:'evidence',before:3,after:null});
 assert.ok(changes.some(c=>c.field==='feedback'&&c.before==='Отзыв'&&c.after===''));
 assert.ok(changes.some(c=>c.field==='status'&&c.after==='finalized'));
 assert.ok(changes.some(c=>c.field==='correction_reasons'&&c.after===null));
 assert.equal(base.scores.position,2);
});
test('initial and unchanged revisions are handled without an invented prior grade',()=>{
 assert.deepEqual(revisionChanges(base,base),[]);
 assert.equal(revisionChanges(null,base).find(c=>c.field==='scores').before,null);
 assert.deepEqual(revisionChanges(base,{...base,status:'finalized'}),[{field:'status',before:'draft',after:'finalized'}]);
});
