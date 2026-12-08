import test from 'node:test';
import assert from 'node:assert/strict';
import {availability,fetchAvailability} from '../web/static/readiness.mjs';
test('model and storage readiness are separate from legacy application_ready flag',()=>{
 assert.equal(availability({application_ready:false,model_ready:true,manual_review_ready:true}).ready,true);
 assert.deepEqual([availability({model_ready:false,manual_review_ready:true}).ready,availability({model_ready:false,manual_review_ready:true}).manual],[false,true]);
 assert.equal(availability({model_ready:true,manual_review_ready:false}).ready,false);
});
test('offline, malformed response and timeout have a safe retry message',async()=>{
 for(const fetcher of [async()=>{throw Error('SECRET');},async()=>({ok:true,json:async()=>{throw Error('SECRET');}}),async(_url,{signal})=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(Error('SECRET'))))]){
  const result=await fetchAvailability(fetcher,5);
  assert.equal(result.ready,false);assert.equal(result.manual,false);assert.doesNotMatch(result.message,/SECRET/);assert.match(result.message,/connection/);
 }
});
