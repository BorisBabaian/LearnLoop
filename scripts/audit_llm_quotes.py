"""Recheck raw attempts, including failures; provenance is not semantic support."""
import json
from pathlib import Path
import sqlite3
from collections import Counter
from learnloop.data.model_exports import load_dev_inputs
from learnloop.domain.contracts import GradingInput, ModelResponse
from learnloop.domain.validation import strict_json
from learnloop.providers.evidence_catalog import quote_candidates

root=Path('reports/llm_quality_v2')
output=root/'quote_provenance_audit.json'
if output.exists():raise ValueError('Audit exists; do not overwrite')
inputs,_,_=load_dev_inputs()
texts={sid:row.input.text for sid,row in inputs.items()}
for path in Path('examples/llm_diagnostics').glob('*.input.json'):
    value=GradingInput.model_validate_json(path.read_bytes());texts[value.submission_id]=value.text
selected=json.loads((root/'selection.json').read_text())['condition']
scopes=[('G','confirmation'),(selected,'confirmation')]
scopes += [(condition,scope) for condition in ('Q','R','S') for scope in ('tuning','controls') if (root/f'{condition}-{scope}.json').exists()]
report={'test_data_used':False,'target_reads':False,'human_semantic_audit':False,
        'note':'Counts raw attempts and exact source membership; constrained choices do not establish relevance or truthful rationale.', 'runs':{}}
with sqlite3.connect('file:data/local/llm-quality-v2.sqlite3?mode=ro',uri=True) as db:
    for condition,scope in scopes:
        data=json.loads((root/f'{condition}-{scope}.json').read_text())
        if data['status']!='complete':raise ValueError('Audit waits for complete runs')
        counts=Counter();bad_ids=set()
        for row in data['results']:
            text=texts[row['submission_id']];choices=set(quote_candidates(text))
            runs=db.execute('SELECT raw_response FROM validation_runs WHERE review_id=? ORDER BY rowid',(row['review_id'],)).fetchall()
            for (raw,) in runs:
                counts['attempts']+=1
                try:parsed=ModelResponse.model_validate(strict_json(raw))
                except (ValueError,TypeError):
                    counts['unparseable_or_invalid_schema_attempts']+=1;continue
                quotes=[q for criterion in parsed.criteria for q in criterion.evidence]
                counts['evidence_producing_attempts']+=bool(quotes)
                counts['quote_strings']+=len(quotes)
                invalid=[q for q in quotes if q not in text]
                counts['nonverbatim_quotes']+=len(invalid)
                counts['attempts_with_nonverbatim_quotes']+=bool(invalid)
                if invalid:bad_ids.add(row['submission_id'])
                if condition!='G':counts['quotes_outside_catalog']+=sum(q not in choices for q in quotes)
        report['runs'][f'{condition}-{scope}']={
            **{name:counts[name] for name in ('attempts','unparseable_or_invalid_schema_attempts','evidence_producing_attempts','quote_strings','nonverbatim_quotes','attempts_with_nonverbatim_quotes','quotes_outside_catalog')},
            'catalog_applied':condition!='G','works_with_nonverbatim_quotes':len(bad_ids),'example_bad_ids':sorted(bad_ids)[:5]}
with output.open('x') as out:json.dump(report,out,indent=2);out.write('\n')
print(json.dumps(report,indent=2))
