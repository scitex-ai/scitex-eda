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
- **Three examples end without a size.** They are sized for all corners. Sizing keeps a
  margin for what the layout adds, and no size on the grid meets the target with it at the
  slow corner (100 °C, 1.62 V). The flow says so and stops before layout.

  | Requirement | Target | Limit with margin | Best at the slow corner |
  |---|---|---|---|
  | `charge_pump_200uA_corners` | 3 % | 2.7 % | 2.97 % |
  | `rx_20mV_corners` | 300 ps | 265 ps | 373 ps |
  | `rx_10mV_corners` | 400 ps | 353 ps | 398 ps |

  Only the grid was searched (144 and 204 sizes). Another topology or a larger size may
  meet these targets.
- **The slicer's layout adds random offset.** In one design (20 mV input) sigma was 4.5 mV
  before layout, 5.8 mV with wire capacitance and 7.2 mV with wire capacitance and
  resistance (40 draws each). The two layout values use the same draws, so the
  increase from resistance is not chance; the first step may partly be. The flow rejects such a
  design and takes a larger one. Wider wires may be better and were not tried.
- **Mismatch** is simulated for the slicer offset and, when the requirements name
  `mismatch_yield_min`, for the charge pump's UP/DOWN difference (standard condition,
  40 draws, a failed draw counts as outside). Both use the typical process, whatever corner the
  slicer's standard condition names; the pump's target is refused at another corner. 40 draws give sigma to about 11 % and a
  share to about 8 %. The pump's size is not chosen for it, so a miss may stay a miss.
- **Antenna check**: each cell alone, with Magic only. The wires added around the cell later
  are not known, so the finished chip needs its own check. Metal density is not checked.
- **Not simulated**: noise, jitter from noise, supply noise, ageing,
  electromigration.
- **Fitted constants** are used for sizing only, never for a verdict:
  `avt_mv_um = 5.0` and the latch weight in the slicer's sigma estimate, and its
  first delay margin of 0.93.
- **Layout area** is not a target. Width and height are in `result.json`, not in `result show`.
- **A missed start-up or pulse charge does not guide the sizing.** The flow reports the miss and
  then only tightens the current mismatch, which may not help. Change the topology instead.
- **Start-up** is tried without random differences between devices, so a pass is no proof for
  every chip.
- **Reference currents and clocks** are ideal sources in every bench.
- **Magic 8.3.679 to 8.3.719** were not tested and are refused.
