# Methods and reproduction

## Reading an experiment

1. Read the case's HSPL policy and knowledge/model fixture in `input/`, together with the independent oracle or reference expectations.
2. Compare rule specifications and selected node–control pairs against the expectations.
3. For physical cases, inspect the native configuration and recorded target, near-match and baseline traffic outcomes. For lifecycle cases, compare completed lifecycle snapshots and verified operations across phases.
4. Consult the recorded verdict. Original identifiers in observations are preserved. Files named `rule_specifications.json`, `selected_pairs.json` and `modeled_paths.json` correspond to the engine's intermediate rules, allocation output and modeled communication paths. These are scientific outputs, not debug traces.

The cases use structured CTI fixtures, including substitutions of threat indicators with laboratory addresses or names specified in the case oracles. The target traffic should be denied only where the corresponding protection applies; near matches and unaffected baseline decisions must stay unchanged. A timeout is a valid observation for a deliberately dropped connection.

## Laboratory

The baseline Kathará lab is in [topology/kathara](topology/kathara/). It defines the laboratory network, service configurations, addressing and local Docker image build definitions. Kathará, Docker and the KIRANE implementation (including the capability catalogue and its Python dependencies) are separate prerequisites. The management nodes in the baseline topology are placeholders; the implementation is run separately. Follow the lab image build script and start the lab in its directory using Kathará. Case-specific models are supplied with each case. For B1/E2.1 the additional access firewall and T0/T1 overlays are provided; for B2/E2.2 the model and recorded forwarding changes are provided in the oracle; for B3/E2.3 the eligibility change is provided. Use a disposable lab and restore the baseline between independent cases.

This repository contains the recorded physical experiment evidence, rather than a standalone automated physical replay suite. Replaying all physical cases requires the separate implementation and executing the documented case conditions and traffic probes. No physical replay was performed while curating this archive.

## Offline allocation replay

From `RQ1/allocation`, use Python 3 with either SciPy (HiGHS) or PuLP/CBC installed. The replay compares greedy and exact solution cardinalities against the original results, using the five modeled coverage instances and three synthetic inputs. Example:

```bash
python3 -m pip install scipy
python3 replay_final.py --out /tmp/kirane-allocation-replay --solver scipy --repeats 25
```

Choose a fresh output directory. New timings depend on hardware, load, solver and execution environment. The original measurements in `timing_summary.csv` are unchanged (milliseconds; multiply the greedy median by 1,000 for microseconds in the paper). The original synthetic instances S1–S3 are labeled AS1–AS3 in the timing table.

## Additional logical case replay

C4, E1 admission and E2 infeasibility include their original independent test runners. Start the KIRANE capability catalogue according to the implementation instructions, activate the Python environment with the implementation dependencies, and use the combined implementation containing all three admission and infeasibility changes. Run each with the absolute path to the engine and a new output directory. Example from the repository root:

```bash
python3 RQ1/negative/C4/run.py /path/to/engine /tmp/kirane-C4
python3 RQ2/admission/run.py /path/to/engine /tmp/kirane-E1-admission
python3 RQ2/network_context/infeasible_update/run.py /path/to/engine /tmp/kirane-E2-infeasibility
```

Runners record full local execution output for diagnosis; the published evidence retains only the relevant result artifacts and structured rejection events. The original predeclared C4 oracle was frozen before execution. In the retained copy its metadata label is clarified to reflect this; its expectations are unchanged. The final recorded verdict is separate.

No full-scale operational, poisoned-CTI, transition atomicity, or deployment recovery evaluation is implied by these materials.
