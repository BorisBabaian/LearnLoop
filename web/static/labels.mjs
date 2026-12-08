// UI translations only. API values and source rubric wording remain unchanged.
export const gradeLabel = value => ({'Not yet':'Not yet',Pass:'Pass',Merit:'Merit',Distinction:'Distinction'}[value] ?? value);
export const reviewStatusLabel = value => ({draft:'Draft',finalized:'Finalized'}[value] ?? value);
export const criterionLabel = value => ({position:'Position',reasoning:'Reasoning',evidence:'Evidence',independent_thinking:'Independent thinking',structure:'Structure',language:'Language'}[value] ?? value);
