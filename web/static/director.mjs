import {reviewerName} from './reviewers.mjs';
import {LearnLoopAPI} from './api.mjs';
import {ratio,median,criterionRows} from './director-core.mjs';
import {criterionLabel} from './labels.mjs';
const api=new LearnLoopAPI(),$=id=>document.getElementById(id);
const text=(id,value)=>{$(id).textContent=String(value);};
const formatValue=value=>value;
let loading=false;
function render(s){
 text('snapshot',`Updated: ${new Date(s.generated_at).toLocaleString('en-GB')}`);
 const selected=$('reviewer-filter').value;
 $('reviewer-filter').replaceChildren(new Option('All reviewers',''),...s.reviewers.map(r=>new Option(reviewerName(r),r)));
 $('reviewer-filter').value=selected;
 text('works',s.works);text('sessions',s.sessions);text('session-detail',`Drafts: ${s.drafts}, finalized: ${s.finalized}`);
 const rate=ratio(s.corrected,s.comparable);text('rate',formatValue(rate.text));text('rate-detail',`${rate.fraction} comparable reviews corrected`);
 const time=median(s.review_elapsed_seconds);text('elapsed',formatValue(time.text));text('elapsed-detail',`Finalized reviews: ${time.n}`);
 text('manual-note',`Without a complete suggestion: ${s.manual}, excluded from the correction rate.`);
 const body=$('criteria-body');body.replaceChildren();
 for(const row of criterionRows(s.criteria)){
  const tr=document.createElement('tr');
  for(const [i,value] of [criterionLabel(row.name),row.fraction,formatValue(row.text)].entries()){
   const td=document.createElement(i===0?'th':'td');if(i===0)td.scope='row';else td.className='num';td.textContent=value;tr.append(td);
  }body.append(tr);
 }
 if(!body.childElementCount){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=3;td.textContent='No finalized reviews with a suggestion to compare yet.';tr.append(td);body.append(tr);}
}
async function load(){
 if(loading)return;
 const from=$('date-from').value,to=$('date-to').value;
 if(from&&to&&from>to){$('notice').hidden=false;text('notice','The start date must not be later than the end date.');return;}
 loading=true;$('notice').hidden=true;
 for(const input of $('filters').elements)input.disabled=true;
 const query=new URLSearchParams();if(from)query.set('date_from',from);if(to)query.set('date_to',to);if($('reviewer-filter').value)query.set('reviewer',$('reviewer-filter').value);
 try{render(await api.request('/analytics/reviews?'+query));}
 catch(e){$('notice').hidden=false;text('notice','Could not refresh the summary. '+e.message);text('snapshot','Refresh failed. Displayed figures may belong to previous filters.');}
 finally{loading=false;for(const input of $('filters').elements)input.disabled=false;}
}
$('filters').onsubmit=e=>{e.preventDefault();load();};
$('reset-filters').onclick=()=>{$('filters').reset();load();};
load();
