# RQ2 — Lifecycle-aware adaptation

## E1 — CTI-driven adaptation

[State matrix](state_matrix.csv) summarizes the L0–L9 campaign. The original machine labels S0–S9 correspond exactly to L0–L9 in the paper. The historical indicator label C2 in these lifecycle records corresponds to CNC-A in the paper and must not be confused with the RQ1 case C2.

| States | Main observation |
|---|---|
| L0–L3 | Baseline followed by source-IP, WAF User-Agent and two proxy domain restrictions |
| L4–L5 | Independently managed IoCs share existing rules; withdrawing one domain IoC retains both proxy rules |
| L6 | Source-IP rule retained, WAF rule removed, qualified destination-IP/port rule added |
| L7–L8 | Final domain owner withdrawn; unchanged reconciliation leaves remaining rules intact |
| L9 | Remaining firewall restrictions withdrawn and baseline restored |

The five additions and five removals concern CTI-managed effective rules. Ownership changes that retain an existing rule need no configuration operation. The successive state directories retain the CTI evidence, ownership/binding records, native configurations and traffic results. See [opposite withdrawal order](reversed_withdrawal/), [IP/port precision](supporting_runs/ip_port_precision/) and [admission](admission/) for additional E1 evidence.

## E2 — Context-driven adaptation

See [network_context](network_context/) for the physical relocation campaigns and additional logical tests. These are separate from E1.
