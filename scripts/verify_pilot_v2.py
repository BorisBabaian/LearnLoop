"""Validate supplied synthetic rows, never generate or tune them to slide targets."""
import csv,json,hashlib
from decimal import Decimal as D
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'reports/pilot_simulation_v2'
rows=list(csv.DictReader((p/'source.csv').open()))
notes=json.loads((p/'source_notes.json').read_text())
assert len({r['submission_id'] for r in rows})==len(rows)
assert all(r['submission_id'].startswith('SIM-') for r in rows)
assert all(r['mode'] in ('manual','assisted') for r in rows)
assert all(D(r['active_minutes']).is_finite() and D(r['active_minutes'])>0 for r in rows)
groups={m:[r for r in rows if r['mode']==m] for m in ('manual','assisted')}
for r in groups['assisted']:
 assert r['band_match'] in ('0','1')
 assert int(r['criteria'])>0 and 0<=int(r['exact_criteria'])<=int(r['criteria'])
for r in groups['manual']:assert all(r[k]=='' for k in ('criteria','band_match','exact_criteria'))
means={m:sum(D(r['active_minutes']) for r in rs)/len(rs) for m,rs in groups.items()}
delta=means['manual']-means['assisted']; a=groups['assisted']
ratings=notes['ratings']['scores']; assert len(ratings)==notes['instructors'] and all(type(x)is int and 1<=x<=5 for x in ratings)
counts=Counter((r['instructor_id'],r['mode']) for r in rows)
assert len(rows)==notes['submissions']==600 and len(counts)==12 and set(counts.values())=={50}
result={'provenance':'SUPPLIED SYNTHETIC CLASSROOM PILOT, no real participants, not v8 inference','source_sha256':{f:hashlib.sha256((p/f).read_bytes()).hexdigest() for f in ('source.csv','source_notes.json')},'period_assumption':notes['period'],'period_verified_from_rows':False,'rows':len(rows),'groups':{m:len(rs) for m,rs in groups.items()},'by_instructor':{i:{m:counts[i,m] for m in groups} for i in sorted({r['instructor_id'] for r in rows})},'means_minutes':{m:str(v) for m,v in means.items()},'saved_minutes':str(delta),'capacity_hours_exact':str(D(25000)*delta/60),'band':{'matches':sum(int(r['band_match']) for r in a),'denominator':len(a)},'criterion':{'matches':sum(int(r['exact_criteria']) for r in a),'denominator':sum(int(r['criteria']) for r in a)},'ratings':{'n':len(ratings),'mean':sum(ratings)/len(ratings)},'limitations':['CSV contains precomputed match indicators, not reference/predicted band pairs. Agreement aggregation can be checked, underlying labels cannot.','No dates or original generator/seed supplied. Four weeks and crossover design are source assumptions.','Ratings have no instructor IDs, interpreted as six synthetic responses per supplied notes.','Source quote about rewriting an explanation does not describe the current local-ML interface. Do not present as observed UX.']}
for key,note in [('manual','manual_mean'),('assisted','assisted_mean')]:assert means[key].quantize(D('.01'))==D(str(notes['handling_time'][note]))
(p/'results.json').write_text(json.dumps(result,indent=2)+'\n')
text=f'''# Supplied synthetic pilot v2 — no real participants

600 synthetic rows, 6 simulated instructors, 50 manual and 50 assisted rows each. Four-week period is a scenario assumption (no row dates). Source files preserved byte-for-byte, no rows regenerated. Historical v1 remains unchanged.

| Measure | Result |
|---|---|
| Assisted band match flags | {result['band']['matches']}/{len(a)} = {100*result['band']['matches']/len(a):.1f}% |
| Assisted exact criterion flags | {result['criterion']['matches']}/{result['criterion']['denominator']} = {100*result['criterion']['matches']/result['criterion']['denominator']:.1f}% |
| Mean manual minutes | {means['manual']:.6f} |
| Mean assisted minutes | {means['assisted']:.6f} |
| Difference of unrounded means | {delta:.6f} minutes |
| Monthly capacity from unrounded means | {D(25000)*delta/60:.6f} h |
| Slide rounding convention | 19.08 - 12.90 = 6.18, 25000*6.18/60 = 2575 h (approximation) |
| Synthetic usefulness ratings | {sum(ratings)}/{len(ratings)} = {sum(ratings)/len(ratings):.6f}/5, displayed 3.7/5 |

Reproduce: `.venv/bin/python scripts/verify_pilot_v2.py`.

The 67.7% statistic aggregates supplied synthetic indicators, it is not measured performance of v8 on new texts. Its nominal definition is overall-band agreement, but the CSV cannot independently establish matching labels. Do not infer real deterioration versus 70.1% offline. Ratings and quotes are generated classroom scenarios, not interviews. Cost remains a separate assumption: local ML $5,100–10,300/month, optional hybrid $5,211–10,508/month. Source notes retain the older hybrid estimate for provenance.
'''
(p/'README.md').write_text(text)
print(json.dumps(result,indent=2))
