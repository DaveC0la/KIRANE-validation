# E2.2 — Forwarding change toward an alternative egress firewall

The model fixtures, HSPL and logical allocation comparisons are in [RQ1/B2](../../../RQ1/context/B2/). The independent physical oracle is in `input/`. The independent oracle specifies the forwarding next hops and paths. The controlled CTI inputs and revalidation outputs are in cti/.

Read `phases/` in order: baseline, T0, T1, T1_repeat, first_non_actionable, withdrawn. Each phase includes recorded traffic checks and inspected native configurations; the enforcement phases include the completed lifecycle state. Packet-capture text records observe traffic on relevant interfaces. Empty capture outputs are meaningful when no matching traffic reached that observation point. The final physical verdict includes the verified add/remove operations, final baseline comparison and phase check counts.
