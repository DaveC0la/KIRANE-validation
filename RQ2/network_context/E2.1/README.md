# E2.1 — Topology change and new access firewall

The model fixtures, HSPL and logical allocation comparisons are in [RQ1/B1](../../../RQ1/context/B1/). The independent physical oracle is in `input/`. The B1 access firewall lab overlay and T0/T1 configurations are provided in input/.

Read `phases/` in order: baseline, T0, T1, T1_repeat, withdrawn. Each phase includes recorded traffic checks and inspected native configurations; the enforcement phases include the completed lifecycle state. Packet-capture text records observe traffic on relevant interfaces. Empty capture outputs are meaningful when no matching traffic reached that observation point. The final physical verdict includes the verified add/remove operations, final baseline comparison and phase check counts.
