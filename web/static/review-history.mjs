// Compare persisted human revisions, never compare to a different review session.
export function revisionChanges(previous,current){
 const changes=[];
 for(const field of ['scores','correction_reasons']){
  const before=previous?.[field]??{},after=current[field]??{};
  for(const criterion of [...new Set([...Object.keys(before),...Object.keys(after)])].sort()){
   if(before[criterion]!==after[criterion])changes.push({field,criterion,before:before[criterion]??null,after:after[criterion]??null});
  }
 }
 for(const field of ['feedback','status']){
  const before=previous?.[field]??null,after=current[field]??null;
  if(before!==after && !(before===null&&after===''))changes.push({field,before,after});
 }
 return changes;
}
