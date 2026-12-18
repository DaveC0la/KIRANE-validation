"""Run C4 against a patched engine, in an isolated temporary checkout."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('engine',type=Path,help='patched refinement-engine directory')
p.add_argument('evidence',type=Path,help='new output directory')
a=p.parse_args(); engine=a.engine.resolve(); evidence=a.evidence.resolve(); fixture=Path(__file__).parent/'input'
evidence.mkdir(parents=True,exist_ok=False)
expected=json.loads((fixture/'reference_expectations.json').read_text())
def load(path): return json.loads(path.read_text())
def normalize(rules):
    return sorted(json.dumps({**rule,'capabilities':sorted(rule['capabilities'],key=lambda c:json.dumps(c,sort_keys=True))},sort_keys=True) for rule in rules)
with tempfile.TemporaryDirectory(prefix='c4-') as tmp:
    work=Path(tmp)/'engine'
    shutil.copytree(engine,work,ignore=shutil.ignore_patterns('.git','__pycache__','*.pyc','intermediate_outputs','refinement.log'))
    shutil.rmtree(work/'ilp_greedy_comparison'/'__pycache__',ignore_errors=True)
    for name in ('custom_templates.yaml','custom_types.yaml'):
        shutil.copy2(fixture/name,work/'src'/name)
    shutil.copy2(fixture/'policy.xml',work/'policy.xml')
    out=work/'intermediate_outputs'; out.mkdir(exist_ok=True)
    proc=subprocess.run([sys.executable,'src/refinement.py','policy.xml'],cwd=work,capture_output=True,text=True)
    (evidence/'stdout.txt').write_text(proc.stdout); (evidence/'stderr.txt').write_text(proc.stderr)
    (evidence/'exit_code.txt').write_text(str(proc.returncode)+'\n')
    for f in out.glob('*.json'): shutil.copy2(f,evidence/f.name)
    if proc.returncode: raise SystemExit('C4 execution failed; inspect evidence')
    reports=[json.loads(line.split('INTENT_REJECTED ',1)[1]) for line in (proc.stdout+'\n'+proc.stderr).splitlines() if 'INTENT_REJECTED ' in line]
    actual=load(out/'intermediate_rules.json'); owners=load(out/'rule_ownership.json'); paths=load(out/'output_paths.json'); kb=load(out/'knowledge_base.json')
    checks={
      'only_expected_rejection':len(reports)==1 and reports[0]['intent_id']==expected['infeasible_intent'] and any(e['message']==expected['expected_rejection'] for e in reports[0]['errors']),
      'rules_match_c2_control':normalize(actual)==normalize(load(fixture/'expected_rules.json')),
      'owners_match':{o['hsplid'] for e in owners['rules'] for o in e['owners']}==set(expected['expected_owner_hsplids']),
      'selected_pairs_match':paths=={expected['feasible_intent']:[['EgressProxy','Squid']]},
      'cache_contains_only_feasible':{h['id'] for h in kb.get('hspl',[])}=={expected['feasible_intent']},
      'rejected_path_not_cached':expected['infeasible_intent'] not in load(out/'intermediate_paths.json'),
    }
    verdict={'checks':checks,'passed':all(checks.values())}
    (evidence/'verdict.json').write_text(json.dumps(verdict,indent=2)+'\n')
    print(json.dumps(verdict,indent=2)); sys.exit(0 if verdict['passed'] else 1)
