# E2.3 — Change in management eligibility with routing unchanged

The model fixtures, HSPL and logical allocation comparisons are in [RQ1/B3](../../../RQ1/context/B3/). The independent physical oracle is in `input/`. The management transition is provided in input/control_states/.

Read `phases/` in order: baseline, T0, T1, T1_repeat, withdrawn. Each phase includes recorded traffic checks and inspected native configurations; the enforcement phases include the completed lifecycle state. Packet-capture text records observe traffic on relevant interfaces. Empty capture outputs are meaningful when no matching traffic reached that observation point. The final physical verdict includes the verified add/remove operations, final baseline comparison and phase check counts.
