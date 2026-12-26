# Changelog

## [Unreleased]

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
