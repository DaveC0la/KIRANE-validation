#!/usr/bin/env python3
"""Replay five original frozen-engine placements and three synthetic allocation inputs."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'source'/'reference'))
sys.path.insert(0,str(ROOT/'source'))
from benchmark import validate_one, select_solver, digest  # noqa:E402
from three_cases import build_cases  # noqa:E402

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=Path('replayed'))
    parser.add_argument('--solver',choices=['auto','pulp','scipy'],default='auto')
    parser.add_argument('--repeats',type=int,default=25)
    a=parser.parse_args()
    if a.out.exists():parser.error(f'Output directory exists, refusing overwrite: {a.out}')
    if not 1<=a.repeats<=1000:parser.error('--repeats outside 1–1000')
    backend,version=select_solver(a.solver)
    metadata=json.loads((ROOT/'real'/'provenance.json').read_text())
    real_report=json.loads((ROOT/'real'/'benchmark_results.json').read_text())
    synthetic_report=json.loads((ROOT/'synthetic'/'three_cases_results.json').read_text())
    recorded_real={r['input_sha256']:r for r in real_report['results']}
    recorded_synth={r['case_id']:r for r in synthetic_report['results']}
    generated=build_cases()
    results=[]
    for p in metadata['validated_trace_entries']:
        wrapped=json.loads((ROOT/p['portable_input']).read_text())
        entry=next(iter(wrapped.values()))
        fingerprint=digest(entry)
        assert fingerprint==p['trace_sha256'],'Real input hash changed'
        result=validate_one(entry,True,backend,a.repeats,p['case'],'real-frozen-engine')
        previous=recorded_real[fingerprint]
        assert (result['greedy_pairs'],result['selected_pairs_greedy'],result['selected_pairs_ilp']) == (previous['greedy_pairs'],previous['selected_pairs_greedy'],previous['selected_pairs_ilp'])
        results.append(result)
    for cid in ('S1','S2','S3'):
        entry=json.loads((ROOT/'synthetic'/f'{cid}_input.json').read_text())
        assert digest(entry)==digest(generated[cid]),'Structural source differs from generator output'
        result=validate_one(entry,False,backend,a.repeats,cid,'synthetic-structural')
        previous=recorded_synth[cid]
        assert (result['selected_pairs_greedy'],result['selected_pairs_ilp'])==(previous['selected_pairs_greedy'],previous['selected_pairs_ilp'])
        results.append(result)
    a.out.mkdir(parents=True)
    (a.out/'replay_results.json').write_text(json.dumps({'status':'RQ1_FINAL_ALLOCATION_REPLAY_PASS', 'backend':backend, 'version':version,'results':results},indent=2)+'\n')
    lines=['# Allocation replay — RQ1','',f'Solver: {backend} {version}. Offline only.','',
    '| Cohort | Case | Paths | Eligible pairs | Greedy | ILP optimum | Greedy ms | ILP ms |',
    '|---|---|---:|---:|---:|---:|---:|---:|']
    for r in results:
        lines.append(f"| {r['cohort']} | {r['label']} | {r['paths']} | {r['candidates']} | {r['selected_pairs_greedy']} | {r['selected_pairs_ilp']} | {r['greedy_timing']['median_ms']:.5f} | {r['ilp_timing']['median_ms']:.5f} |")
    (a.out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'status':'RQ1_FINAL_ALLOCATION_REPLAY_PASS','solver':backend,'real_instances':5,'synthetic_cases':3},indent=2))

if __name__=='__main__':main()
