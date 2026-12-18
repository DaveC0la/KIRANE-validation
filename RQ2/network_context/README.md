# E2 — Network-context adaptation

| Campaign | Context change | Initial → new control | Scope |
|---|---|---|---|
| [E2.1](E2.1/) | Access firewall introduced (B1) | Guest Firewall → B1 Access Firewall | Physical |
| [E2.2](E2.2/) | Forwarding changes (B2) | Edge Firewall → Branch Firewall | Physical |
| [E2.3](E2.3/) | Control eligibility changes (B3) | Guest Firewall → Edge Firewall | Physical |
| [Shared withdrawal](shared_withdrawal/) | Migration with multiple owners and subsequent withdrawals in either order | Branch Firewall | Logical |
| [Infeasible update](infeasible_update/) | New path with no eligible coverage | Previous desired state retained, new context rejected | Logical |
| [Intent changes](intent_changes/) | Removal and restoration of applicable intents | Compare complete and reduced desired states | Logical |

Each physical campaign documents the accepted baseline, initial enforcement, completed T1 reallocation, unchanged-state reconciliation, and final withdrawal. E2.2 additionally documents the first non-actionable evaluation. The persistent state and traffic observations are retained at each measured phase, along with the independent oracle and verified configuration operations. These are completed-phase outcomes, not a guarantee of uninterrupted enforcement during transitions.

Each campaign has one verified addition at initial deployment, one addition and one removal during migration, and one removal at final withdrawal. The paper's migration counts (one addition and one removal) refer to the transition, not the entire campaign. Reconciliation under unchanged inputs requires no additional operations.
