"""Logical network-context update rejection; no configuration deployment."""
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

state_files = ('intermediate_rules.json', 'rule_ownership.json', 'ioc_registry.json',
               'knowledge_base.json', 'intermediate_paths.json', 'output_paths.json', 'placement_trace.json')

with tempfile.TemporaryDirectory(prefix='n03c-') as tmp:
    def setup(name):
        work = Path(tmp)/name
        shutil.copytree(engine, work, ignore=shutil.ignore_patterns('.git', '__pycache__', '*.pyc', 'intermediate_outputs', 'refinement.log', 'placement_trace.json'))
        shutil.copy2(fixture/'custom_types.yaml', work/'src/custom_types.yaml')
        shutil.copy2(fixture/'policy.xml', work/'policy.xml')
        (work/'intermediate_outputs').mkdir(exist_ok=True)
        return work

    def run(work, stage, template, exit_expected):
        dst = evidence/stage; dst.mkdir()
        shutil.copy2(fixture/template, work/'src/custom_templates.yaml')
        proc = subprocess.run([sys.executable, 'src/refinement.py', 'policy.xml'], cwd=work, capture_output=True, text=True)
        (dst/'stdout.txt').write_text(proc.stdout); (dst/'stderr.txt').write_text(proc.stderr)
        (dst/'exit_code.txt').write_text(str(proc.returncode)+'\n')
        for f in (work/'intermediate_outputs').glob('*.json'): shutil.copy2(f, dst/f.name)
        trace = work/'ilp_greedy_comparison/placement_trace.json'
        if trace.exists(): shutil.copy2(trace, dst/trace.name)
        if proc.returncode != exit_expected:
            raise SystemExit(f'{stage}: expected exit {exit_expected}, got {proc.returncode}; inspect {dst}')
        logs = (proc.stdout+'\n'+proc.stderr).splitlines()
        def reports(marker): return [json.loads(line.split(marker+' ',1)[1]) for line in logs if marker+' ' in line]
        state = {'rules': load(dst/'intermediate_rules.json'), 'owners': load_rule_ownership_snapshot(dst/'rule_ownership.json'), 'paths': load(dst/'output_paths.json'), 'degraded': reports('INFEASIBLE_UPDATE'), 'rejected': reports('INTENT_REJECTED')}
        state['bytes'] = {name:(dst/name).read_bytes() for name in state_files}
        return state

    warm = setup('warm')
    t0 = run(warm, 'T0', 'T0.yaml', 0)
    t1 = run(warm, 'T1', 'T1.yaml', expected['expected_rejected_update_exit'])
    repeat = run(warm, 'T1_repeat', 'T1.yaml', expected['expected_rejected_update_exit'])
    t2 = run(warm, 'T2_restored_context', 'T0.yaml', 0)
    cold = run(setup('cold'), 'T1_cold_control', 'T1.yaml', 0)
    bad, good = expected['degraded_intent'], expected['independent_intent']
    expected_rules = load(fixture/'expected_rules.json')
    checks = {
        'baseline_rules_match_oracle': normalize(t0['rules']) == normalize(expected_rules),
        'baseline_two_independent_owners': len(t0['owners']) == 2 and {o.hsplid for e in t0['owners'].values() for o in e['owners']} == {bad,good} and all(len(e['owners']) == 1 for e in t0['owners'].values()),
        'baseline_no_rejection': not t0['degraded'] and not t0['rejected'],
        'cold_control_only_infeasible_intent_rejected': len(cold['rejected']) == 1 and cold['rejected'][0]['intent_id'] == bad and not cold['degraded'],
        'cold_control_independent_rule_feasible': normalize(cold['rules']) == normalize([r for r in expected_rules if r['hsplid'] == good]) and cold['paths'] == {good:[expected['independent_pair']]},
    }
    for name,state in [('T1',t1),('T1_repeat',repeat)]:
        report = state['degraded'][0] if len(state['degraded']) == 1 else {}
        paths = report.get('attempted_paths',{}).get(bad,[])
        delta = asdict(compute_desired_rule_delta(t0['owners'], state['owners']))
        save(evidence/name/'retained_snapshot_delta.json', delta)
        checks.update({
            name+'_explicit_rejected_update_not_current_coverage': report.get('status') == 'update_rejected' and report.get('previous_desired_state_retained') is True and report.get('current_coverage_established') is False and set(report.get('failed_intents',{})) == {bad} and not state['rejected'],
            name+'_old_path_and_new_uncovered_path': expected['prior_path'] in paths and expected['uncovered_path'] in paths,
            name+'_all_previous_state_files_unchanged': state['bytes'] == t0['bytes'],
            name+'_no_retained_snapshot_delta': not delta['add'] and not delta['remove'] and not delta['ownership_changed'] and len(delta['retain']) == 2,
        })
    checks.update({
        'restored_context_success': not t2['degraded'] and not t2['rejected'],
        'restored_context_rules_owners_and_pairs': normalize(t2['rules']) == normalize(expected_rules) and t2['owners'] == t0['owners'] and t2['paths'] == t0['paths'],
    })
    verdict = {'checks': checks, 'passed': all(checks.values())}
    save(evidence/'verdict.json', verdict)
    print(json.dumps(verdict, indent=2)); sys.exit(0 if verdict['passed'] else 1)
