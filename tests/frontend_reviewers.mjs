import test from 'node:test';
import assert from 'node:assert/strict';
import {reviewers,reviewerName} from '../web/static/reviewers.mjs';
import {errorMessage} from '../web/static/errors.mjs';
test('demo reviewer IDs remain distinct from display names and historical identities',()=>{
 assert.equal(new Set(reviewers.map(r=>r.id)).size,3);
 for(const r of reviewers)assert.equal(reviewerName(r.id),r.name);
 assert.equal(reviewerName('qa_final_ui'),'Sam Taylor — demo check');
 assert.equal(reviewerName('unrecognized-secret-id'),'Archived reviewer');
 assert.doesNotMatch(errorMessage('stale_revision'),/[А-Яа-я]/);
 assert.doesNotMatch(errorMessage('internal_private_path'),/internal_private_path/);
});
