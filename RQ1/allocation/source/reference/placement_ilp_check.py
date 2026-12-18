"""Independent minimum-cardinality ILP oracle for atomic bundle/path placement.

Run against a freshly generated schema-v2 placement_trace.json. The oracle does
not import or run the RefinementEngine placement algorithm.
"""
import argparse
import json
from pathlib import Path

KEY_SEP = "\u0001"


def instance(entry):
    """Validate a trace and return (bundles, paths, candidates, selected).

    candidates maps (device, control) to per-path capability sets and ranking data.
    """
    if entry.get("schema_version") != 2:
        raise ValueError(
            "Old placement trace: rerun refinement to generate schema_version=2"
        )

    paths = entry["paths"]
    if not paths:
        raise ValueError("Trace has no paths")

    bundles = {}
    for b in entry["bundles"]:
        bid = b["bundle_id"]
        caps = frozenset(b["placement_capabilities"])
        if not bid or not caps or bid in bundles:
            raise ValueError("Invalid or duplicate atomic bundle")
        bundles[bid] = caps

    if not bundles:
        raise ValueError(
            "Trace has no atomic bundles; manual placements are unsupported"
        )

    candidates = {}
    for encoded, meta in entry["candidates"].items():
        parts = encoded.split(KEY_SEP)
        if len(parts) != 2 or not all(parts):
            raise ValueError(f"Invalid candidate identifier: {encoded!r}")

        pair = tuple(parts)

        if ("path_caps" not in meta
                or len(meta["path_caps"]) != len(paths)):
            raise ValueError(
                f"Missing/invalid per-path capabilities: {pair}"
            )

        per_path = tuple(
            frozenset(caps) for caps in meta["path_caps"]
        )

        if any(
            caps and pair[0] not in path
            for caps, path in zip(per_path, paths)
        ):
            raise ValueError(
                f"Candidate has capabilities off-path: {pair}"
            )

        if set().union(*per_path) != set(meta["caps"]):
            raise ValueError(
                f"Candidate's capability union disagrees: {pair}"
            )

        candidates[pair] = {
            "path_caps": per_path,
            "min_index": meta["min_index"],
            "freq": meta["freq"],
        }

    selected = [tuple(pair) for pair in entry["selected"]]

    if (len(set(selected)) != len(selected)
            or any(len(p) != 2 for p in selected)):
        raise ValueError("Invalid/duplicate selected pairs")

    return bundles, paths, candidates, set(selected)


def coverage(bundles, paths, candidates):
    """Derive eligible (bundle, path) requirements for each pair."""
    return {
        pair: {
            (bid, idx)
            for idx, available in enumerate(meta["path_caps"])
            for bid, required in bundles.items()
            if required <= available
        }
        for pair, meta in candidates.items()
    }


def covers_all(selected, bundles, paths, candidates):
    required = {
        (bid, idx)
        for bid in bundles
        for idx in range(len(paths))
    }

    cover = coverage(bundles, paths, candidates)

    return (
        selected <= candidates.keys()
        and required <= set().union(
            *(cover[p] for p in selected)
        )
    )


def greedy_replay(bundles, paths, candidates):
    """Deterministic replay for trace consistency, not the optimality oracle."""
    remaining = {
        (bid, idx)
        for bid in bundles
        for idx in range(len(paths))
    }

    cover = coverage(bundles, paths, candidates)
    selected = set()

    while remaining:
        ranked = []

        for pair, c in cover.items():
            gain = c & remaining

            if gain and pair not in selected:
                meta = candidates[pair]
                ranked.append((
                    (
                        -len(gain),
                        -len({idx for _, idx in gain}),
                        meta["min_index"],
                        -meta["freq"],
                        *pair,
                    ),
                    pair,
                ))

        if not ranked:
            return None

        _, best = min(ranked)
        selected.add(best)
        remaining -= cover[best]

    return selected


def ilp(bundles, paths, candidates):
    """Solve min sum(x_pair), subject to full bundle coverage on every path."""
    import pulp

    required = {
        (bid, idx)
        for bid in bundles
        for idx in range(len(paths))
    }

    cover = coverage(bundles, paths, candidates)

    if any(
        not any(req in c for c in cover.values())
        for req in required
    ):
        return None

    pairs = sorted(candidates)

    model = pulp.LpProblem(
        "atomic_bundle_path_cover",
        pulp.LpMinimize
    )

    x = {
        pair: pulp.LpVariable(f"x_{i}", cat="Binary")
        for i, pair in enumerate(pairs)
    }

    # Strict minimum cardinality, with no weighted tie-break approximation.
    model += pulp.lpSum(x.values())

    for i, req in enumerate(sorted(required)):
        model += (
            pulp.lpSum(
                x[pair]
                for pair in pairs
                if req in cover[pair]
            ) >= 1
        ), f"r_{i}"

    model.solve(pulp.PULP_CBC_CMD(msg=False))

    if pulp.LpStatus[model.status] != "Optimal":
        raise RuntimeError(
            "ILP solver did not prove optimality: "
            f"{pulp.LpStatus[model.status]}"
        )

    chosen = {
        pair for pair in pairs
        if x[pair].value() > 0.5
    }

    if not covers_all(chosen, bundles, paths, candidates):
        raise RuntimeError("ILP produced an invalid placement")

    return chosen


def evaluate(entry):
    bundles, paths, candidates, selected = instance(entry)

    replay = greedy_replay(
        bundles, paths, candidates
    )

    optimum = ilp(
        bundles, paths, candidates
    )

    feasible = covers_all(
        selected, bundles, paths, candidates
    )

    return {
        "paths": len(paths),
        "bundles": len(bundles),
        "selected_count": len(selected),
        "optimum_count": (
            None if optimum is None else len(optimum)
        ),
        "feasible": feasible,
        "replay_match": replay == selected,
        "optimal": (
            feasible
            and optimum is not None
            and len(selected) == len(optimum)
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", nargs="?", default=None)
    parser.add_argument("--trace", dest="trace_option")
    args = parser.parse_args()

    path = (
        args.trace_option
        or args.trace
        or str(Path(__file__).with_name("placement_trace.json"))
    )

    with open(path, encoding="utf-8") as f:
        entries = json.load(f)

    print(
        f"{'HSPL':34} {'bundles':>7} {'paths':>5} "
        f"{'greedy':>6} {'ILP':>5} status"
    )

    all_valid = True

    for hspl, entry in sorted(entries.items()):
        try:
            result = evaluate(entry)
        except (ValueError, KeyError) as exc:
            raise SystemExit(
                f"Invalid trace for {hspl}: {exc}"
            ) from exc

        status = (
            "INVALID" if not result["feasible"]
            else "OPTIMAL" if result["optimal"]
            else "SUBOPTIMAL"
        )

        if not result["replay_match"]:
            status += "/REPLAY-MISMATCH"

        all_valid &= (
            result["feasible"]
            and result["replay_match"]
        )

        print(
            f"{hspl:34} "
            f"{result['bundles']:>7} "
            f"{result['paths']:>5} "
            f"{result['selected_count']:>6} "
            f"{str(result['optimum_count']):>5} "
            f"{status}"
        )

    if not all_valid:
        raise SystemExit(
            "Invalid or inconsistent recorded engine selections"
        )

    print(
        "Note: different optimal sets are equivalent "
        "when cardinalities match."
    )


if __name__ == "__main__":
    main()
