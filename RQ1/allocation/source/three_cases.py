#!/usr/bin/env python3
"""Supplementary RQ1 allocation experiment: three structurally different abstract path-coverage instances.

No live engine, network device, TOSCA, or firewall interaction occurs.
Requires PuLP/CBC or SciPy/HiGHS. Reuses reference greedy-replay and independent ILP.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'reference'))
from benchmark import validate_one, select_solver, file_hash  # noqa: E402
from placement_ilp_check import instance, coverage, covers_all, greedy_replay  # noqa: E402

CAP = 'IpDestinationAddressConditionCapability'
SEP = '\u0001'
CASES = {
    'S1': {'label': 'Complementary coverage (greedy optimal)', 'paths': 6,
           'candidates': 4, 'greedy': 2, 'optimal': 2, 'excess_pct': 0.0},
    'S2': {'label': 'High-coverage hub plus local alternatives', 'paths': 12,
           'candidates': 5, 'greedy': 5, 'optimal': 4, 'excess_pct': 25.0},
    'S3': {'label': 'Two competing hubs with local and cross-branch alternatives', 'paths': 16,
           'candidates': 8, 'greedy': 6, 'optimal': 4, 'excess_pct': 50.0},
}


def as_trace(case_id: str, path_members: list[list[str]], description: str) -> dict:
    """Construct *actual* schema-v2 per-path candidate capability arrays from member lists."""
    paths = [list(members) + [f'{case_id}_Link{i:02d}'] for i, members in enumerate(path_members, 1)]
    devices = sorted({name for members in path_members for name in members})
    candidates = {}
    for dev in devices:
        indices = [i for i, p in enumerate(paths) if dev in p]
        candidates[f'{dev}{SEP}IpTables'] = {
            'path_caps': [[CAP] if dev in path else [] for path in paths],
            'caps': [CAP],
            'min_index': min(paths[i].index(dev) for i in indices),
            'freq': len(indices),
        }
    return {
        'schema_version': 2,
        'src_subnet': f'Synthetic{case_id}Source',
        'dst_subnet': f'Synthetic{case_id}Destination',
        'paths': paths,
        'req_capabilities': [CAP],
        'placement_capabilities': [CAP],
        'bundles': [{'bundle_id': f'{case_id}_SingleAtomicBundle',
                     'placement_capabilities': [CAP]}],
        'candidates': candidates,
        'selected': [],  # NOT an engine-recorded selection: evaluated through greedy replay.
        'description': description + '; abstract allocation-only fixture, NOT TOSCA or Kathara',
    }


def build_cases() -> dict[str, dict]:
    # S1: A and B each cover four, and together cover all six. C and D add alternatives.
    s1 = as_trace('S1', [
        ['S1A', 'S1C'], ['S1A', 'S1D'],
        ['S1A', 'S1B'], ['S1A', 'S1B'],
        ['S1B', 'S1C'], ['S1B', 'S1D'],
    ], 'Complementary coverage: two high-coverage pairs form a 2-pair optimum')
    # S2: a hub covers two out of three paths within each of four independent branches;
    # each local pair covers all three paths in its branch, including one hub cannot cover.
    # Greedy selects hub for its immediate 8-path gain, then all four locals for residuals.
    members = []
    for i in range(1, 5):
        local = f'S2Local{i}'
        members += [['S2Hub', local], ['S2Hub', local], [local]]
    s2 = as_trace('S2', members,
                  'Four local branches: global hub covers 8; each local covers 3 with a unique residual path')
    # S3: 16-path single connected incidence structure. Four local controls each
    # cover one branch of four paths. The first hub covers the first two paths
    # of each branch (eight paths); the second covers the third path of each
    # branch (four paths). Greedy picks both hubs, then requires four local
    # controls to cover the four distinct residual paths. The ILP selects only
    # the four locals, which together cover all paths.
    #
    # Two non-dominated cross-branch candidates cover five paths each and
    # compete in the candidate set; each covers exactly one residual path.
    # This keeps the instance integrated, not a repetition of an isolated
    # 6-path counterexample. Every candidate covers multiple paths.
    s3_members = []
    for i in range(1, 5):
        local = f'S3Local{i}'
        s3_members.extend([
            [local, 'S3HubAlpha'],
            [local, 'S3HubAlpha'],
            [local, 'S3HubBeta'],
            [local],
        ])
    # Indexes are zero-based; positions also appear in the coverage CSV.
    for i in (0, 3, 4, 10, 14):
        s3_members[i].append('S3CrossWest')
    for i in (2, 6, 8, 12, 15):
        s3_members[i].append('S3CrossEast')
    s3 = as_trace('S3', s3_members,
                  'Two hubs, four complementary locals and two cross-branch alternatives; '
                  '16-path integrated synthetic allocation')
    return {'S1': s1, 'S2': s2, 'S3': s3}


def validate_expected(case_id: str, entry: dict, backend: str, repeats: int):
    expected = CASES[case_id]
    result = validate_one(entry, False, backend, repeats, case_id + ' - ' + expected['label'],
                          'synthetic-structural')
    for key, desired in [('paths', expected['paths']), ('candidates', expected['candidates']),
                         ('selected_pairs_greedy', expected['greedy']),
                         ('selected_pairs_ilp', expected['optimal']),
                         ('relative_excess_percent', expected['excess_pct'])]:
        if result[key] != desired:
            raise RuntimeError(f'{case_id}: {key}: got {result[key]}, expected {desired}')
    bundles, paths, candidates, _ = instance(entry)
    cov = coverage(bundles, paths, candidates)
    pairs = sorted(candidates)
    assert covers_all(greedy_replay(bundles, paths, candidates), bundles, paths, candidates)
    matrix = []
    for i, path in enumerate(paths):
        matrix.append({'path': f'P{i+1}', 'nodes': path,
                       'eligible_pairs': [list(pair) for pair in pairs
                                          if any((bundle_id, i) in cov[pair] for bundle_id in bundles)]})
    return result, matrix


def read_existing_real_results(path: Path | None):
    if path is None:
        return None
    source = json.loads(path.read_text(encoding='utf-8'))
    real = [r for r in source['results'] if r['cohort'] == 'real-frozen-engine']
    if source.get('status') != 'BENCHMARK_VALID' or len(real) != 5 or source.get('real_instances') != 5:
        raise RuntimeError('Existing benchmark is not the validated 5-trace real cohort')
    if any(r['selected_pairs_greedy'] != r['selected_pairs_ilp'] or not r.get('frozen_engine_replay_match') for r in real):
        raise RuntimeError('Existing real cohort lacks confirmed greedy replay or minimum cardinality')
    return {'source_file': str(path), 'source_sha256': file_hash(path),
            'count': 5, 'all_optimal': True,
            'note': 'Read-only reference to original 5 B-series traces; NOT rerun in this experiment.'}


def pretty_pair(p):
    return p[0] + '/' + p[1]


def execute(out: Path, repeats: int, solver: str, existing_real: Path | None):
    backend, version = select_solver(solver)
    out.mkdir(parents=True, exist_ok=True)
    entries = build_cases()
    existing = read_existing_real_results(existing_real)
    results = []
    input_manifest = {}
    detail_lines = []
    md = ['# RQ1 — Structural allocation-quality benchmark (three synthetic cases)', '',
          '**Scope:** In-memory schema-v2 path/capability inputs; no full RefinementEngine execution, '
          'TOSCA, Kathará, deployment or traffic.', '',
          f'ILP backend: **{backend} {version}**. Greedy: archived frozen-algorithm replay. '
          f'Timing: warmup + {repeats} repetitions.', '',
          '| Case | Paths | Candidates | Greedy | ILP optimal | Excess | Greedy median (ms) | ILP median (ms) |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for case_id, entry in entries.items():
        result, matrix = validate_expected(case_id, entry, backend, repeats)
        dest = out / f'{case_id}_input.json'
        dest.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        matrix_dest = out / f'{case_id}_coverage.csv'
        with matrix_dest.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.writer(handle)
            names = sorted(entry['candidates'])
            writer.writerow(['path', 'nodes', *[name.replace(SEP, '/') for name in names]])
            for i, item in enumerate(matrix):
                elig = {SEP.join(pair) for pair in item['eligible_pairs']}
                writer.writerow([item['path'], ' -> '.join(item['nodes']),
                                 *[int(name in elig) for name in names]])
        input_manifest[case_id] = {'input_sha256': file_hash(dest), 'coverage_sha256': file_hash(matrix_dest)}
        result['case_id'] = case_id
        results.append(result)
        md += [f"| {case_id} — {CASES[case_id]['label']} | {result['paths']} | {result['candidates']} | "
               f"{result['selected_pairs_greedy']} | {result['selected_pairs_ilp']} | "
               f"{result['relative_excess_percent']:.1f}% | {result['greedy_timing']['median_ms']:.5f} | "
               f"{result['ilp_timing']['median_ms']:.5f} |"]
        detail_lines.extend(['', f'### {case_id}: {CASES[case_id]["label"]}',
                   f'- Exact input: `{dest.name}`; coverage matrix: `{matrix_dest.name}`.',
                   f'- Greedy pairs: {", ".join(pretty_pair(p) for p in result["greedy_pairs"])}.',
                   f'- ILP pairs: {", ".join(pretty_pair(p) for p in result["ilp_pairs"])}.'])
    md += ['', '## Selected pairs for each case', *detail_lines, '',
           'The three synthetic cases are intentionally selected to exhibit different outcomes.',
           'They are **not a representative statistical distribution** of network topologies.',
           'Larger input path count does not by itself establish a scaling law; ILP setup is included in timings.',
           'The previously verified B-series real cohort remains separate and unchanged.']
    if existing:
        md += ['', f"Existing operational cohort: 5/5 minimum-cardinality (read-only SHA-256 `{existing['source_sha256']}`)"]
    summary = {'status': 'RQ1_STRUCTURAL_THREE_CASES_PASS',
               'experiment': 'RQ1-ALLOCATION-QUALITY-STRUCTURAL-V2',
               'model': 'schema-v2 synthetic path/candidate incidence',
               'backend': backend, 'backend_version': version, 'repeats': repeats,
               'source_hashes': {'reference_benchmark.py': file_hash(HERE/'reference'/'benchmark.py'),
                                 'reference_placement_ilp_check.py': file_hash(HERE/'reference'/'placement_ilp_check.py'),
                                 'three_cases.py': file_hash(__file__)},
               'inputs': input_manifest,
               'reference_real_cohort': existing, 'results': results,
               'notes': ['No physical topology, engine execution or device deployment in synthetic cases',
                         'Synthetic scenarios selected deliberately for 0%, 25%, 50% gaps',
                         'Greedy and ILP use same frozen-candidate/path-capability input',
                         'CBC/HiGHS solver setup included in reported ILP timings']}
    (out/'three_cases_results.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    (out/'RESULTS.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print(json.dumps({'status': summary['status'], 'backend': backend,
                      'cases': [{k: v for k, v in r.items() if k in
                                 ('case_id', 'paths', 'candidates', 'selected_pairs_greedy',
                                  'selected_pairs_ilp', 'relative_excess_percent')}
                                for r in results],
                      'original_real_cohort_preserved': existing is not None,
                      'output_directory': str(out)}, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', default='RQ1-allocation-three-cases', help='Separate output directory')
    p.add_argument('--solver', default='auto', choices=('auto', 'pulp', 'scipy'))
    p.add_argument('--repeats', type=int, default=25)
    p.add_argument('--existing-real-results', type=Path, default=None,
                   help='Optional original five-case benchmark_results.json; read-only verification')
    args = p.parse_args()
    if not 1 <= args.repeats <= 1000:
        p.error('1 <= --repeats <= 1000 required')
    if args.existing_real_results is not None and not args.existing_real_results.is_file():
        p.error('Existing real-results file not found')
    execute(Path(args.out).expanduser().resolve(), args.repeats, args.solver, args.existing_real_results)


if __name__ == '__main__':
    main()
