export function availability(health){
 if(health?.manual_review_ready!==true)return {ready:false,manual:false,message:'Saving is temporarily unavailable. Keep this page open to retain unsaved edits.'};
 if(health.model_ready!==true)return {ready:false,manual:true,message:'Automatic grading is unavailable. You can review this work manually.'};
 return {ready:true,manual:true,message:'Ready to grade'};
}
export async function fetchAvailability(fetcher=globalThis.fetch.bind(globalThis),timeoutMs=5000){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeoutMs);
 try{
  const response=await fetcher('/health',{signal:controller.signal,cache:'no-store'});
  if(!response.ok)throw new Error('unavailable');
  return availability(await response.json());
 }catch{return {ready:false,manual:false,message:'Cannot reach the server. Keep this page open to retain unsaved edits and check the connection again.'};}
 finally{clearTimeout(timer);}
}
