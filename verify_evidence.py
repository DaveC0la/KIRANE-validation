#!/usr/bin/env python3
"""Check the distributed evidence and consistency of the recorded results.
Does not execute the Refiner, deploy rules, replay traffic or benchmark timing.
"""
from pathlib import Path
import csv
import hashlib
import json

root = Path(__file__).resolve().parent

def read(name):
    return json.loads((root / name).read_text())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate():
    listed = {}
    for line in (root / "SHA256SUMS.txt").read_text().splitlines():
        checksum, name = line.split("  ", 1)
        assert name not in listed
        listed[name] = checksum
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*")
              if p.is_file() and p.name != "SHA256SUMS.txt"}
    assert actual == set(listed), "Missing or unexpected files"
    assert all(digest(root / n) == h for n, h in listed.items()), "File hash mismatch"

    for i in range(1, 8):
        q = f"RQ1/scenarios/A{i}"
        assert read(f"{q}/observations/semantic_verdict.json")["pass"]
        if i == 1:
            v = read(f"{q}/observations/traffic_and_rule_verdict.json")
            assert v["basic_traffic_and_rule_presence_checks_pass"]
            assert v["baseline_firewall_rules_preserved"]
        else:
            assert read(f"{q}/observations/physical_verdict.json")["pass"]
    for i in range(1, 4):
        assert read(f"RQ1/negative/C{i}/reported_verdict.json")["pass"]
        for phase in ("T0", "T1_cold", "T1_warm", "T1_repeat"):
            assert read(f"RQ1/context/B{i}/logical/{phase}/verdict.json")["pass"]

    cases = {"RQ1/negative/C4": 6, "RQ2/admission": 17,
             "RQ2/network_context/infeasible_update": 15}
    for path, count in cases.items():
        v = read(f"{path}/verdict.json")
        assert v["passed"] and len(v["checks"]) == count and all(v["checks"].values())
    q = "RQ1/negative/C4"
    ex = read(f"{q}/input/reference_expectations.json")
    ev = read(f"{q}/results/rejections.json")
    assert len(ev) == 1 and ev[0]["details"]["intent_id"] == ex["infeasible_intent"]
    assert set(read(f"{q}/results/selected_pairs.json")) == {ex["feasible_intent"]}
    q = "RQ2/admission/results"
    for phase in ("T1", "T1_repeat"):
        delta = read(f"{q}/{phase}/desired_delta.json")
        assert not any(delta[k] for k in ("add", "remove", "ownership_changed"))
        for name in ("rule_specifications", "rule_ownership", "selected_pairs"):
            assert read(f"{q}/T0/{name}.json") == read(f"{q}/{phase}/{name}.json")
    q = "RQ2/network_context/infeasible_update/results"
    for phase in ("T1", "T1_repeat"):
        events = read(f"{q}/{phase}/rejections.json")
        assert len(events) == 1 and events[0]["event"] == "INFEASIBLE_UPDATE"
        assert not events[0]["details"]["current_coverage_established"]
        assert events[0]["details"]["previous_desired_state_retained"]
        delta = read(f"{q}/{phase}/retained_snapshot_delta.json")
        assert not any(delta[k] for k in ("add", "remove", "ownership_changed"))

    with (root / "RQ2/state_matrix.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 10 and [r["state"] for r in rows] == [f"L{i}" for i in range(10)]
    assert sum(int(r["additions"]) for r in rows) == 5
    assert sum(int(r["removals"]) for r in rows) == 5
    for i in range(1, 10):
        assert read(f"RQ2/states/L{i}/reported_results/L{i}_VERDICT.json")["pass"]
    v = read("RQ2/states/L9/reported_results/L9_VERDICT.json")
    assert v["verified_additions"] == v["verified_removals"] == 5
    assert v["active_effective_rules"] == 0 and v["baseline_controls_preserved"]

    for i, count in enumerate((116, 88, 91), start=1):
        q = f"RQ2/network_context/E2.{i}"
        v = read(f"{q}/physical_verdict.json")
        assert v["P2_P3_state_byte_identical"] and v["final_owner_records"] == 0
        assert all(v["baseline_final_configuration_match"].values())
        assert v["total_checks"] == count
        assert sum(r["passed"] for r in v["physical_checks"].values()) == count
        for obs in v["physical_checks"].values():
            assert obs["passed"] == obs["total"]
            assert (root / q / obs["source"]).is_file()
        ops = v["operation_records"]
        assert len(ops) == 4 and all(op["status"] == "verified" for op in ops)
        assert [op["kind"] for op in ops].count("add") == 2
        assert [op["kind"] for op in ops].count("remove") == 2
        assert digest(root / q / "phases/T1/lifecycle_state.json") == digest(
            root / q / "phases/T1_repeat/lifecycle_state.json")
    for v in read("RQ2/network_context/shared_withdrawal/verdict.json").values():
        assert v["passed"] and not v["physical_deployment"] and v["repeat_operations"] == 0
    q = "RQ2/network_context/intent_changes/results"
    for phase, rules, owners in (("cold", 9, 12), ("reduced_cold", 7, 7),
                                 ("reduced_warm", 7, 7), ("restored_warm", 9, 12)):
        v = read(f"{q}/{phase}/rule_ownership.json")["rules"]
        assert len(v) == rules and sum(len(r["owners"]) for r in v) == owners

    with (root / "RQ1/allocation/timing_summary.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 8
    for r in rows:
        greedy, ilp = int(r["greedy_pairs"]), int(r["ilp_pairs"])
        assert abs(float(r["excess_pct"]) - 100 * (greedy - ilp) / ilp) < 1e-8
    print(f"Evidence integrity and consistency checks passed ({len(listed)} files).")
    print("Physical observations are recorded results; this check does not replay them.")

if __name__ == "__main__":
    validate()
