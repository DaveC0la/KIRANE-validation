"""Logical admission experiment: established state, rejected addition, repeat.

Uses the actual Refiner and desired-state reconciler. No native rules deployed.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('engine', type=Path)
p.add_argument('evidence', type=Path)
a = p.parse_args()
engine, evidence = a.engine.resolve(), a.evidence.resolve()
fixture = Path(__file__).resolve().parent / 'input'
evidence.mkdir(parents=True, exist_ok=False)

def load(p): return json.loads(p.read_text())
def save(p, data): p.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
def normalize(rules):
    return sorted(json.dumps({**r, 'capabilities': sorted(r['capabilities'], key=lambda c: json.dumps(c, sort_keys=True))}, sort_keys=True) for r in rules)

expected = load(fixture/'reference_expectations.json')
sys.path.insert(0, str(engine/'src'))
from engine.rule_ownership_persistence import load_rule_ownership_snapshot
from engine.desired_state_reconciliation import compute_desired_rule_delta

with tempfile.TemporaryDirectory(prefix='n03b-') as tmp:
    work = Path(tmp)/'engine'
    shutil.copytree(engine, work, ignore=shutil.ignore_patterns('.git', '__pycache__', '*.pyc', 'intermediate_outputs', 'refinement.log', 'placement_trace.json'))
    shutil.copy2(fixture/'custom_types.yaml', work/'src/custom_types.yaml')
    shutil.copy2(fixture/'policy.xml', work/'policy.xml')
    out = work/'intermediate_outputs'; out.mkdir(exist_ok=True)

    def run(stage, template):
        dst = evidence/stage; dst.mkdir()
        shutil.copy2(fixture/template, work/'src/custom_templates.yaml')
        proc = subprocess.run([sys.executable, 'src/refinement.py', 'policy.xml'], cwd=work, capture_output=True, text=True)
        (dst/'stdout.txt').write_text(proc.stdout); (dst/'stderr.txt').write_text(proc.stderr)
        (dst/'exit_code.txt').write_text(str(proc.returncode)+'\n')
        for f in out.glob('*.json'): shutil.copy2(f, dst/f.name)
        trace = work/'ilp_greedy_comparison/placement_trace.json'
        if trace.exists(): shutil.copy2(trace, dst/trace.name)
        if proc.returncode: raise SystemExit(f'{stage} failed; inspect {dst}')
        # Also retain a plainly named copy of the exact ownership snapshot.
        shutil.copy2(dst/'rule_ownership.json', dst/'owners_snapshot.json')
        reports = [json.loads(line.split('REQUIREMENT_REJECTED ',1)[1]) for line in (proc.stdout+'\n'+proc.stderr).splitlines() if 'REQUIREMENT_REJECTED ' in line]
        return {'rules': load(dst/'intermediate_rules.json'), 'owners': load_rule_ownership_snapshot(dst/'owners_snapshot.json'), 'kb': load(dst/'knowledge_base.json'), 'registry': load(dst/'ioc_registry.json'), 'paths': load(dst/'output_paths.json'), 'reports': reports}

    stages = {'T0': run('T0', 'T0.yaml'), 'T1': run('T1', 'T1.yaml'), 'T1_repeat': run('T1_repeat', 'T1.yaml')}
    baseline = stages['T0']; hid = expected['intent_id']; old = expected['admitted_ioc_id']; new = expected['rejected_ioc_id']
    checks = {
        'baseline_matches_c2': normalize(baseline['rules']) == normalize(load(fixture/'expected_rules.json')),
        'baseline_owner': {(o.hsplid,o.ioc_id) for entry in baseline['owners'].values() for o in entry['owners']} == {(hid,old)},
        'baseline_no_rejection': not baseline['reports'],
    }
    prev = baseline
    for name in ('T1', 'T1_repeat'):
        state = stages[name]
        delta = asdict(compute_desired_rule_delta(prev['owners'], state['owners']))
        save(evidence/name/'desired_delta.json', delta)
        checks.update({
            name+'_only_new_requirement_rejected': len(state['reports']) == 1 and state['reports'][0]['intent_id'] == hid and state['reports'][0]['ioc_ids'] == [new],
            name+'_same_rules': normalize(state['rules']) == normalize(baseline['rules']),
            name+'_same_owners': state['owners'] == baseline['owners'],
            name+'_same_pair': state['paths'] == {hid:[expected['expected_pair']]},
            name+'_no_desired_changes': not delta['add'] and not delta['remove'] and not delta['ownership_changed'] and len(delta['retain']) == len(baseline['owners']),
            name+'_registry_only_admitted': {i['ioc_id'] for i in state['registry']['indicators']} == {old},
            name+'_rejected_condition_not_cached': not any(c['capability'] == 'HttpReqHdrUserAgentConditionCapability' for c in state['kb'].get('reqcapability', []) if c['hsplid'] == hid) and state['kb'].get('_rejected_requirements') == {hid:[new]},
        })
        prev = state
    verdict = {'checks': checks, 'passed': all(checks.values())}
    save(evidence/'verdict.json', verdict)
    print(json.dumps(verdict, indent=2)); sys.exit(0 if verdict['passed'] else 1)
