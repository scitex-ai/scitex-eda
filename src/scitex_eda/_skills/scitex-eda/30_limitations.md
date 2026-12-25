---
description: |
  [TOPIC] Limitations
  [DETAILS] What the flow does not do and which numbers rest on fitted constants.
tags: [scitex-eda-limitations]
---

# Limitations

- **Not silicon.** Every number is a simulation. Nothing has been fabricated.
- **Four circuit types**: ring oscillator, current-mode transmit driver, clocked
  slicer, charge pump. No complete PLL or SerDes.
- **Layout style**: one NMOS row and one PMOS row, no shared diffusion between
  devices, no resistors or capacitors, no guard rings, no common centroid.
- **Two equally good device orders can perform differently.** The charge pump's mismatch
  was 2.96 % with one and 4.68 % with the other (limit 5 %). The choice is fixed,
  so the same requirement gives the same layout, but it is not optimised.
- **Corners**: process, temperature and supply together at the conditions in the
  requirements file. Only ss, ff and tt are used in the examples.
- **Mismatch** is simulated for the slicer offset only, with 40 draws. That gives
  sigma to about 11 %.
- **Not simulated**: noise, jitter from noise, supply noise, ageing,
  electromigration.
- **Fitted constants** are used for sizing only, never for a verdict:
  `avt_mv_um = 5.0` and the latch weight in the slicer's sigma estimate, and its
  first delay margin of 0.93.
- **Reference currents and clocks** are ideal sources in every bench.
- **Magic 8.3.679 to 8.3.719** were not tested and are refused.
