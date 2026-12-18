# KIRANE — Validation material

**Knowledge-Driven Security Policy Refinement: Extensible and Adaptive Network Enforcement for Evolving Security Contexts**

Supplementary experimental material for the manuscript submitted to IEEE Transactions on Dependable and Secure Computing.

KIRANE stands for **Knowledge-driven Intent Refinement for Adaptive Network Enforcement**. This repository provides the experimental inputs, independently specified expected outcomes, rule specifications and installed configurations, traffic observations, and recorded verdicts supporting the paper. It is organized by research question and case identifier, not by development chronology.

## Experiment index

| Paper case | Experimental purpose | Material |
|---|---|---|
| A1–A7 | Semantic enforcement across firewalls, WAF and proxies; knowledge extension | [RQ1/scenarios](RQ1/scenarios/) |
| B1–B3 | Allocation under different topology, forwarding and management constraints | [RQ1/context](RQ1/context/) |
| C1–C4 | Unsupported and infeasible intents, including mixed feasible/infeasible inputs | [RQ1/negative](RQ1/negative/) |
| Allocation quality | Greedy versus ILP on five modeled and three synthetic instances | [RQ1/allocation](RQ1/allocation/) |
| E1 (L0–L9) | Physical CTI-driven adaptation, shared rules, selective withdrawal and unchanged-state reconciliation | [RQ2/states](RQ2/states/), [state matrix](RQ2/state_matrix.csv) |
| E1 (supporting cases) | Opposite withdrawal order, IP/port precision and admission of a new requirement | [reverse withdrawal](RQ2/reversed_withdrawal/), [IP/port precision](RQ2/supporting_runs/ip_port_precision/), [admission](RQ2/admission/) |
| E2.1–E2.3 | Physical relocation after topology, forwarding or management changes | [RQ2/network_context](RQ2/network_context/) |
| E2 (supporting cases) | Shared rule migration and subsequent withdrawals, rejected infeasible update, intent removal/re-addition | [shared withdrawal](RQ2/network_context/shared_withdrawal/), [infeasible update](RQ2/network_context/infeasible_update/), [intent changes](RQ2/network_context/intent_changes/) |

The [validation network](topology/) contains the topology diagram, addressing, Kathará lab definitions, device startup configurations and the structured CTI dataset. See [methods and reproduction](METHODS.md) for interpreting and replaying the material.

## Evidence scope

This is a curated collection of the completed experimental observations, their input fixtures and case-level results. It is not a raw version history or a complete operational audit log. Scientific negative cases and expected denial outcomes are retained, including connection timeouts caused by deployed DROP rules. Logical-only cases do not constitute traffic-level deployment evidence. Historical records may retain the original prototype name, identifiers, and S0–S9 state labels; these correspond to KIRANE and L0–L9 in the manuscript.

The Converter and Translator are not evaluated. Configuration rules were produced using the experimental reference generator. Application-layer traffic was HTTP, not an evaluation of TLS interception. The Extractor and correctness of CTI are outside the evaluation scope.

Run `python3 verify_evidence.py` from the repository root to verify the distributed evidence, recorded verdicts and file hashes without starting the laboratory. This is an offline consistency check, not a fresh execution of the physical experiments.
