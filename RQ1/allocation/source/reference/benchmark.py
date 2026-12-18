#!/usr/bin/env python3
"""RQ1 offline placement quality benchmark (never invokes RefinementEngine/Kathara).

Real cohort: find schema-v2 placement traces produced by the frozen engine.
Stress cohort: deterministic abstract path/bundle set-cover instances.
Greedy replay: exact frozen ranking from placement_ilp_check.py.
Reference: independently formulated binary ILP via PuLP/CBC or SciPy/HiGHS.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path

from placement_ilp_check import instance, greedy_replay, covers_all, coverage

SEP = '\u0001'
CAP = 'IpDestinationAddressConditionCapability'


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_stress(groups):
    assert groups > 0
    paths = []
    members = []
    for g in range(groups):
        a,b,c = f'Group{g:02d}A',f'Group{g:02d}B',f'Group{g:02d}C'
        paths.extend([
            [a,b,f'Link{g:02d}p1'], [a,b,f'Link{g:02d}p2'],
            [a,c,f'Link{g:02d}p3'], [a,c,f'Link{g:02d}p4'],
            [b,f'Link{g:02d}p5'], [c,f'Link{g:02d}p6']
        ])
        members.extend((a,b,c))
    candidates = {}
    for dev in members:
        indices = [i for i,p in enumerate(paths) if dev in p]
        by_path = [[CAP] if dev in p else [] for p in paths]
        candidates[f'{dev}{SEP}IpTables'] = {
            'path_caps':by_path, 'caps':[CAP],
            'min_index':min(paths[i].index(dev) for i in indices),
            'freq':len(indices)
        }
    return {
        'schema_version':2,
        'src_subnet':'SyntheticSource', 'dst_subnet':'SyntheticDestination',
        'paths':paths,
        'req_capabilities':[CAP], 'placement_capabilities':[CAP],
        'bundles':[{'bundle_id':'SyntheticSingleAtomicBundle',
                    'placement_capabilities':[CAP]}],
        'candidates':candidates,
        'selected':[],
        'description':'Abstract placement instance; not a Kathara/real routing topology'
    }


def select_solver(name):
    if name in ('auto','pulp'):
        try:
            import pulp
            solver=pulp.PULP_CBC_CMD(msg=False)
            if solver.available(): return 'pulp-cbc',getattr(pulp,'__version__','unknown')
        except ImportError: pass
        if name=='pulp': raise RuntimeError('PuLP with CBC is unavailable; use --solver scipy or install PuLP')
    if name in ('auto','scipy'):
        try:
            import scipy
            from scipy.optimize import milp
            return 'scipy-highs',scipy.__version__
        except ImportError: pass
        if name=='scipy':raise RuntimeError('SciPy optimize.milp is unavailable')
    raise RuntimeError('No binary MILP solver available. Install pulp (CBC) or scipy (HiGHS) in an isolated benchmark environment.')


def solve_ilp(bundles,paths,candidates,backend):
    requirements=sorted((bid,i) for bid in bundles for i in range(len(paths)))
    cov=coverage(bundles,paths,candidates)
    if any(not any(r in v for v in cov.values()) for r in requirements):return None
    pairs=sorted(candidates)
    if backend=='pulp-cbc':
        import pulp
        prob=pulp.LpProblem('atomic_bundle_path_cover',pulp.LpMinimize)
        x=[pulp.LpVariable(f'x_{i}',cat='Binary') for i in range(len(pairs))]
        prob+=pulp.lpSum(x)
        for j,r in enumerate(requirements):
            prob+=pulp.lpSum(x[i] for i,p in enumerate(pairs) if r in cov[p]) >= 1,f'requirement_{j}'
        prob.solve(pulp.PULP_CBC_CMD(msg=False))
        if pulp.LpStatus[prob.status]!='Optimal':raise RuntimeError(f'ILP status {pulp.LpStatus[prob.status]}')
        chosen={p for i,p in enumerate(pairs) if x[i].value()>0.5}
    elif backend=='scipy-highs':
        import numpy as np
        from scipy.optimize import milp,Bounds,LinearConstraint
        # Each requirement must be covered by >=1 chosen pair.
        m=np.array([[int(r in cov[p]) for p in pairs] for r in requirements],dtype=float)
        res=milp(c=np.ones(len(pairs)),integrality=np.ones(len(pairs)),
                 bounds=Bounds(np.zeros(len(pairs)),np.ones(len(pairs))),
                 constraints=LinearConstraint(m,np.ones(len(requirements)),np.full(len(requirements),np.inf)),
                 options={'disp':False})
        if not res.success or res.status != 0:raise RuntimeError(f'HiGHS did not prove optimality: {res.message}')
        chosen={p for i,p in enumerate(pairs) if res.x[i]>0.5}
    else: raise ValueError('unknown ILP backend')
    if not covers_all(chosen,bundles,paths,candidates):raise RuntimeError('ILP output does not cover all atomic requirements')
    return chosen


def measure(func,repeats):
    # One solver warmup to avoid counting first-use imports as routine solve time.
    func()
    timings=[]
    for _ in range(repeats):
        start=time.perf_counter_ns()
        func()
        timings.append((time.perf_counter_ns()-start)/1e6)
    return {'median_ms':round(statistics.median(timings),5),
            'p95_ms':round(sorted(timings)[min(len(timings)-1,int(.95*(len(timings)-1)))],5),
            'samples':len(timings)}


def validate_one(entry,recorded,backend,repeats,label,cohort):
    bundles,paths,candidates,selected=instance(entry)
    g=greedy_replay(bundles,paths,candidates)
    if g is None:raise ValueError(f'{label}: greedy found infeasible case')
    if not covers_all(g,bundles,paths,candidates):raise ValueError(f'{label}: greedy failed path coverage')
    if recorded and g!=selected:raise ValueError(f'{label}: recorded frozen-engine allocation differs from greedy replay')
    optimum=solve_ilp(bundles,paths,candidates,backend)
    if optimum is None:raise ValueError(f'{label}: ILP found infeasible case')
    result={
      'label':label,'cohort':cohort,
      'input_sha256':digest(entry), 'paths':len(paths),'bundles':len(bundles),
      'candidates':len(candidates), 'selected_pairs_greedy':len(g),
      'selected_pairs_ilp':len(optimum),'optimal':len(g)==len(optimum),
      'excess_pairs':len(g)-len(optimum),
      'relative_excess_percent':round(100*(len(g)-len(optimum))/len(optimum),3),
      'greedy_pairs':sorted(map(list,g)),'ilp_pairs':sorted(map(list,optimum)),
      'frozen_engine_replay_match':True if recorded else None,
    }
    result['greedy_timing']=measure(lambda:greedy_replay(bundles,paths,candidates),repeats)
    result['ilp_timing']=measure(lambda:solve_ilp(bundles,paths,candidates,backend),repeats)
    return result


def collect(roots):
    inventory=[]; good=[]; seen=set()
    for root in roots:
        if not root.exists():
            inventory.append({'path':str(root),'status':'ROOT_NOT_FOUND'});continue
        files=sorted(root.rglob('placement_trace.json')) if root.is_dir() else [root]
        for f in files:
            if not f.is_file() or f.stat().st_size>10_000_000:continue
            try:
                content=json.loads(f.read_text())
                if not isinstance(content,dict):raise ValueError('expected a dictionary of trace entries')
                v2=0; old=0
                for key,entry in sorted(content.items()):
                    if not isinstance(entry,dict) or entry.get('schema_version')!=2:
                        old+=1;continue
                    v2+=1
                    fingerprint=digest(entry)
                    if fingerprint in seen:continue
                    seen.add(fingerprint)
                    good.append((f'{f.parent.parent.name}/{key} [{fingerprint[:8]}]', entry, str(f)))
                inventory.append({'path':str(f),'sha256':file_hash(f),'schema_v2_entries':v2,
                                  'legacy_or_invalid_entries':old,'status':'INSPECTED'})
            except Exception as ex:
                inventory.append({'path':str(f),'status':'UNREADABLE','error':str(ex)})
    return inventory,good


def run(args):
    inventory,real=collect([Path(x).expanduser().resolve() for x in args.roots])
    out=Path(args.out).expanduser().resolve()
    out.mkdir(parents=True,exist_ok=True)
    (out/'inventory.json').write_text(json.dumps({'files':inventory,'deduplicated_v2_entries':len(real)},indent=2)+'\n')
    if args.inventory:
        print(json.dumps({'status':'INVENTORY_COMPLETE','deduplicated_v2_entries':len(real),'files':inventory},indent=2))
        print('Saved:',out/'inventory.json')
        return
    backend,solver_version=select_solver(args.solver)
    results=[];errors=[]
    for label,entry,path in real:
        try:
            r=validate_one(entry,True,backend,args.repeats,label,'real-frozen-engine')
            r['source_file']=path
            results.append(r)
        except Exception as e: errors.append({'label':label,'source_file':path,'error':str(e)})
    stress_groups=[1,2,4,8]
    for n in stress_groups:
        entry=make_stress(n)
        r=validate_one(entry,False,backend,args.repeats,f'stress-{n:02d}-groups','synthetic-stress')
        assert r['selected_pairs_greedy']==3*n,(n,r)
        assert r['selected_pairs_ilp']==2*n,(n,r)
        (out/f'synthetic_stress_{n:02d}.json').write_text(json.dumps(entry,indent=2)+'\n')
        results.append(r)
    real_results=[r for r in results if r['cohort']=='real-frozen-engine']
    manifest={
        'status':'BENCHMARK_VALID' if real_results and not errors else 'PARTIAL_NO_REAL_INSTANCES' if not real_results and not errors else 'ERRORS_IN_REAL_INSTANCES',
        'experiment':'RQ1-ALLOCATION-QUALITY','backend':backend,'backend_version':solver_version,
        'python_version':sys.version,'platform':platform.platform(),
        'algorithm':'frozen greedy-ranking replay vs independent binary minimum-cardinality ILP',
        'oracle_code_sha256':file_hash(Path(__file__).with_name('placement_ilp_check.py')),
        'benchmark_code_sha256':file_hash(__file__),
        'real_instances':len(real_results),'synthetic_instances':len(results)-len(real_results),
        'real_greedy_optimal_fraction':sum(r['optimal'] for r in real_results)/len(real_results) if real_results else None,
        'timing_scope':'Offline allocation from in-memory candidate coverage; solver setup included; engine parsing, CLIPS, conversion, deployment excluded',
        'notes':['Stress traces are deterministic abstract placement instances, NOT deployed topologies.',
                 'Greedy replay is verified against recorded frozen-engine selection on each real trace.',
                 'Old-schema traces are excluded; consult inventory.json.',
                 'Synthetic cases deliberately expose a greedy limitation and are not representative-average estimates.'],
        'issues':errors,'results':results
    }
    (out/'benchmark_results.json').write_text(json.dumps(manifest,indent=2)+'\n')
    lines=['# RQ1 allocation-quality benchmark','',
           f"Status: **{manifest['status']}**. Solver: {backend} {solver_version}. Real traces: {len(real_results)}. Synthetic stress instances: {len(results)-len(real_results)}.",
           '', '| Cohort | Instance | Paths | Pairs eligible | Greedy | ILP | Excess | Greedy median (ms) | ILP median (ms) |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:
        lines.append(f"| {r['cohort']} | {r['label'].replace('|','/')} | {r['paths']} | {r['candidates']} | {r['selected_pairs_greedy']} | {r['selected_pairs_ilp']} | {r['relative_excess_percent']}% | {r['greedy_timing']['median_ms']} | {r['ilp_timing']['median_ms']} |")
    lines += ['',f"Real-cohort optimality fraction: **{manifest['real_greedy_optimal_fraction']}** (None if no real traces).",'',
              'Synthetic instances are intentionally challenging and **must not be pooled** with real cases for average performance or generalisation.',
              'Timing is limited to offline allocation/solver setup. It is not an end-to-end RefinementEngine speedup measurement.']
    if errors:
        lines+=['','## Real-trace errors']
        lines+=['- '+e['label']+': '+e['error'] for e in errors]
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:manifest[k] for k in ('status','backend','real_instances','synthetic_instances','real_greedy_optimal_fraction','issues')},indent=2))
    print('Saved:',out/'benchmark_results.json','and',out/'RESULTS.md')
    if errors:sys.exit(2)
    if not real_results:print('WARNING: Only synthetic stress results. Find or regenerate fresh schema-v2 A/B traces.')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--roots',nargs='*',default=[],help='Directories or exact placement_trace.json files')
    ap.add_argument('--out',default='rq1_allocation_quality_results')
    ap.add_argument('--inventory',action='store_true')
    ap.add_argument('--solver',choices=['auto','pulp','scipy'],default='auto')
    ap.add_argument('--repeats',type=int,default=25)
    a=ap.parse_args()
    if not 1 <= a.repeats <= 1000:ap.error('--repeats must be between 1 and 1000')
    run(a)

if __name__=='__main__': main()
