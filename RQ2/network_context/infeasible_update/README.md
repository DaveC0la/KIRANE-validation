# E2 — Rejected update with loss of coverage

T0 contains a baseline feasible intent and an independent feasible intent. T1 adds a path that lacks eligible coverage for the former. The cold control rejects the infeasible intent and still produces the independent rule; the warm update instead explicitly rejects the new desired state, preserves the previously recorded state and reports that current-context coverage has not been established. The repeated infeasible update behaves identically. T2 restores the original context and succeeds. The expected nonzero status of T1 and its repeat denotes a rejected update, not an experimental malfunction.

The final verdict reports 15 passing checks. The `retained_snapshot_delta.json` files, structured rejection events and prior/final allocation outputs provide the evidence. This case is logical only: the previous desired state is not represented as protection of the new uncovered path.
