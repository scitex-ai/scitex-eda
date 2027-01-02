# Changelog

## [Unreleased]

## [0.2.3] - 2027-01-02

- Oscillator: a ring that runs above about 1.1 GHz and needs some time to settle was reported as "no
  oscillation". It is now measured with a finer step over the same time. The log says "no steady
  oscillation measured" when nothing could be measured.

## [0.2.2] - 2027-01-02

- Sizing: wire capacitance given for a net that the circuit does not have is ignored. Such a net
  was held by a capacitor alone, and ngspice 42 then stopped in some runs with `nan`.
- When no size meets the targets, the simulator logs of the sizing step are kept.
- The log says how many sizes could not be simulated. They used to count as sizes that missed.
- A simulation that broke off, stopped early or ran out of time is now "not computed" everywhere: in
  the log, at every corner, in the random draws, in the tuning curve and in the verdict. It used to
  look like a missed target. The verdict is then "incomplete"; "fail" needs a value that was computed.
- The exit status of every program is read. A simulator that crashed or was stopped by the system is
  "not computed", also when its data looks whole. ngspice 41 and 42 end with status 0 after an
  aborted simulation, so its log and the last computed point are checked as well.
- Receiver sizing accepts a size only when every mismatch draw was computed and lies inside the ramp.
- Every simulation is checked once against its own analysis line: every planned value
  for `.dc` and `.ac`; start, end and no gap for `.tran`. One missing point is "not computed". A
  `.dc` line with two sweeps is refused, because ngspice does not write the outer value. ngspice itself
  has to report one finished analysis with as many rows as the file has.
- Data of a simulation that stopped early is refused. ngspice writes the part it has, and only the
  charge pump bench checked that it was complete.
- THIRD_PARTY.md: the licences of netgen, KLayout and numpy are stated more exactly.

## [0.2.1] - 2026-12-31

- First version on PyPI with the changes of 0.2.0, which was tagged but not uploaded. The
  program itself is the same.
- Releases are built on GitHub's own machines, and the files are inspected before the upload.
  The built documentation is no longer inside the package; it is at scitex-eda.readthedocs.io.

## [0.2.0] - 2026-12-31

- Charge pump: optional target `startup_us`. The supply and the reference rise from zero in
  six ways, and both currents must be there in time. A pump can pass every other check and
  still stay off when the power comes on.
- Charge pump: optional target `pulse_charge_max`. When UP and DOWN pulse together, no charge
  should be left. The value at 0.9 V was reported before; it is now judged together with the
  values at both ends of the output range. A pump can be balanced in the middle only.
- Charge pump: optional target `mismatch_yield_min`. Real transistors differ a little from
  each other by chance. 40 randomly varied copies are simulated, and the share that stays
  within `mismatch_max` is judged. Standard condition only, and its corner must be `tt`.
- Simulations that stopped early, and empty or non-finite data, are refused for the charge
  pump and never judged as a complete run. A randomly varied copy that cannot be simulated
  counts as outside.
- Charge pump: both exact ends of the output range are judged, interpolated between 0.05 V
  steps. Before, a range that did not fit the steps was judged at the steps inside it only.
- Requirements are refused when a number is not finite. For the charge pump also when a share
  is above 1 (`mismatch_max: 5` does not mean 5 %), when the output range is reversed or
  leaves the supply, and when a pulse does not fit into its period.
- `result show` prints the random mismatch and names what was not checked, as a table too.
- The standard, high- and low-threshold 1.8 V transistors are counted in netlists. The last
  two were skipped before.
- The installation page gives every step from an empty Ubuntu 24.04.
- Requirements files of earlier versions keep their meaning and their hash, apart from the
  values named above.
- Antenna check with Magic on every layout: metal that collects charge while the chip is
  made can destroy a gate. It covers the cell alone, not the wires added around it later.
- A fifth planted fault, a gate with far too much metal, proves that the check ran.
  Results of earlier versions still verify; their table shows "not run" for this check.
- A layout file counts as written when it holds shapes, not when it is larger than 1000
  bytes. Very small cells were refused before.
- `skills get` accepts a page name without `.md`, and names `skills list` when there is no
  such page.

## [0.1.1] - 2026-12-25

- Oscillators: the tuning range of a corner stops at the supply of that corner. Before,
  the slow corner (1.62 V) was also swept at 1.8 V control voltage. The verdicts of the
  examples do not change; all of them reach their target at 1.0 V or below.
- `result show` prints the tuning range and says whether the target is inside. It no
  longer prints MISSED for a value that is not judged.
- The log says when the tuning curves are being simulated.
- README and documentation open in plain words, with a picture.
- Skills: what `judge` means, how to set start sizes and rounds, where the layout size is.
  An AI agent that had only these pages designed two oscillators and reported the gaps.

## [0.1.0] - 2026-12-25

First release.

- Flow: frozen requirement, sizing, layout, DRC with Magic and KLayout, LVS with
  netgen, extraction with and without resistance, independent test bench, corners.
- Circuits: ring oscillator, transmit driver, clocked slicer, charge pump.
- PDK: SKY130 (variant A), kept behind one interface.
- Every run plants four faults and fails when one is not found.
- Command line, Python API, and pages for Claude Code and Codex.
