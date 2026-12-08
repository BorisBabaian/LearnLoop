// Authoring only: no archive targets, grading rules or model calls.
const names={position:'Position',reasoning:'Reasoning',evidence:'Evidence',independent_thinking:'Independent thinking',structure:'Structure',language:'Language'};
const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])])):value;
const hash=async text=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),b=>b.toString(16).padStart(2,'0')).join('');
export async function buildSubmission(draft){
 if(!draft.text.trim()||!draft.prompt.trim()||!draft.submission_id.trim()||!draft.assignment_id.trim()||!draft.rubric_version.trim())throw new Error('Provide the work title, assignment, rubric version and student text.');
 const criteria=draft.criteria;
 if(criteria.length<3||criteria.length>5)throw new Error('The rubric must contain 3 to 5 criteria.');
 if(new Set(criteria.map(c=>c.criterion)).size!==criteria.length||criteria.some(c=>!names[c.criterion]||c.descriptors.length!==4||c.descriptors.some((d,i)=>d.band!==i+1||!d.descriptor.trim())))throw new Error('The rubric must contain all four levels for every criterion.');
 const input={schema_version:'1.0.0',request_id:draft.request_id,submission_id:draft.submission_id.trim(),assignment_id:draft.assignment_id.trim(),prompt:draft.prompt,text:draft.text,rubric_version:draft.rubric_version.trim(),criteria};
 input.text_hash=await hash(input.text);input.rubric_hash=await hash(JSON.stringify(canonical({rubric_version:input.rubric_version,criteria})));
 return {input,data_version:'manual-input-v1'};
}
export function mountSubmissionForm({api,onCreated,canOpen}){
 const dialog=document.createElement('dialog');dialog.className='new-submission';dialog.setAttribute('aria-labelledby','new-work-title');
 dialog.innerHTML=`<form><h2 id="new-work-title">Add work</h2><p>Choose an assignment and paste the student response. No scores are needed at this step.</p><fieldset class="author-fields"><label>Assignment<select name="assignment_id" required><option value="">Loading assignments…</option></select></label><p class="assignment-scope">Data Analytics assignments from the project dataset.</p><details class="assignment-preview"><summary>View assignment instructions</summary><p class="assignment-prompt"></p><p class="assignment-criteria"></p></details><label>Work title<input name="submission_id" required maxlength="128" placeholder="For example, Response 12 — Group A"></label><label>Student response<textarea name="text" required rows="9" placeholder="Paste the complete student response"></textarea></label></fieldset><p class="author-error" role="alert"></p><p class="author-storage" role="status"></p><div class="review-actions"><button type="button" class="secondary author-close">Close</button><button type="button" class="secondary author-retry" hidden>Reload assignments</button><button type="submit" class="primary">Add work</button></div></form>`;
 document.body.append(dialog);
 const form=dialog.querySelector('form'),fields=form.querySelector('fieldset'),error=form.querySelector('.author-error'),save=form.querySelector('[type=submit]'),select=form.elements.assignment_id;
 const key='learnloop:new-submission-v2';let cached=null,legacy=null;try{cached=JSON.parse(sessionStorage.getItem(key));legacy=JSON.parse(sessionStorage.getItem('learnloop:new-submission'));}catch{}
 let requestId=cached?.request_id??crypto.randomUUID(),pending=cached?.pending??null,busy=false,catalog=[];
 for(const name of ['submission_id','text'])form.elements[name].value=cached?.[name]??legacy?.[name]??'';
 function preview(){const a=catalog.find(a=>a.assignment_id===select.value);form.querySelector('.assignment-preview').hidden=!a;form.querySelector('.assignment-prompt').textContent=a?.prompt??'';form.querySelector('.assignment-criteria').textContent=a?'Rubric criteria are already configured: '+a.criteria.map(c=>names[c.criterion]??c.name).join(', ')+'.':'';}
 function draft(){return {submission_id:form.elements.submission_id.value,text:form.elements.text.value,assignment_id:select.value,request_id:requestId,pending};}
 function stash(){try{sessionStorage.setItem(key,JSON.stringify(draft()));form.querySelector('.author-storage').textContent='Your input is saved in this tab.';}catch{form.querySelector('.author-storage').textContent='Could not save a local copy. Keep this tab open.';}}
 async function loadCatalog(){
  save.disabled=true;error.textContent='';form.querySelector('.author-retry').hidden=true;
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
  try{let response=await fetch('/static/assignment-catalog.json',{signal:controller.signal});if(response.status===404)response=await fetch('/static/demo-assignment-catalog.json',{signal:controller.signal});if(!response.ok)throw Error();const data=await response.json();if(!Array.isArray(data.items)||!data.items.length)throw Error();catalog=data.items;form.querySelector('.assignment-scope').textContent=data.provenance??'Assignments from your separately supplied course catalog.';
   select.replaceChildren(new Option('Choose an assignment',''),...catalog.map(a=>new Option(a.assignment_id+' — '+a.title,a.assignment_id)));
   select.value=cached?.assignment_id??'';preview();
  }catch{error.textContent='Could not load assignments. Your text is retained. Try loading again.';form.querySelector('.author-retry').hidden=false;}
  finally{clearTimeout(timer);save.disabled=!catalog.length;}
 }
 form.querySelector('.author-retry').onclick=loadCatalog;
 form.addEventListener('input',stash);select.onchange=()=>{preview();stash();};
 dialog.addEventListener('cancel',e=>{if(busy)e.preventDefault();else stash();});form.querySelector('.author-close').onclick=()=>{if(!busy){stash();dialog.close();}};
 document.getElementById('new-submission').onclick=()=>{if(!canOpen())return;fields.disabled=!!pending;error.textContent=pending?'Saving has not been confirmed. Retry to recover the same submission without a duplicate.':'';dialog.showModal();if(!catalog.length)loadCatalog();};
 form.onsubmit=async e=>{e.preventDefault();if(busy)return;busy=true;save.disabled=true;error.textContent='';
  try{const assignment=catalog.find(a=>a.assignment_id===select.value);if(!pending&&!assignment)throw Error('Choose an assignment from the list.');
   pending=pending??await buildSubmission({...assignment,...draft()});stash();fields.disabled=true;
   const created=await api.createSubmission(pending);pending=null;cached=null;try{sessionStorage.removeItem(key);sessionStorage.removeItem('learnloop:new-submission');}catch{}
   dialog.close();form.reset();preview();form.querySelector('.author-storage').textContent='';requestId=crypto.randomUUID();await onCreated(created);
  }catch(e){if(!e.uncertain){pending=null;fields.disabled=false;}error.textContent=e.message;stash();}
  finally{busy=false;save.disabled=!catalog.length;fields.disabled=!!pending;}
 };
}
