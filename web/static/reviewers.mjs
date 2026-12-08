// Fictional demo identities, not authentication or evidence of real pilot users.
export const reviewers=[{id:'demo_alex',name:'Alex Morgan'},{id:'demo_jamie',name:'Jamie Parker'},{id:'demo_sam',name:'Sam Taylor'}];
const archived={local_teacher:'Local reviewer',ui_cards_check:'Alex Morgan — demo check',ui_manual_check:'Jamie Parker — demo check',qa_final_ui:'Sam Taylor — demo check',qa_missing_model:'Casey Reed — error rehearsal'};
export const reviewerName=id=>reviewers.find(r=>r.id===id)?.name??archived[id]??'Archived reviewer';
