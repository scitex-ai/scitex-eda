"""Draw the pages behind docs/flow.png and docs/overview.png. The layout is the real one of a run.

    python scripts/draw_flow_figure.py RUN_DIR/roundN/1_layout.tcl docs/flow.html
    python scripts/draw_flow_figure.py RUN_DIR/roundN/1_layout.tcl docs/overview.html RUN_DIR/result.json

Then take a screenshot of the page with any browser: flow 1200 x 584, overview 1200 x 364.
"""

import json
import re
import sys
from pathlib import Path

LAYERS = (  # bottom to top: paint name, colour, opacity
    ("nwell", "#dfe3e8", 1),
    ("ndiff ndc nsd nsc", "#4f9d69", 0.9),
    ("pdiff pdc psd psc", "#c9853f", 0.9),
    ("poly pc", "#b5423c", 0.85),
    ("li", "#7a6bb0", 0.55),
    ("m1", "#2f6fb3", 0.6),
    ("viali", "#1b2a3a", 1),
)
BOX = re.compile(r"box ([-\d.]+)um ([-\d.]+)um ([-\d.]+)um ([-\d.]+)um; paint (\w+)")

STEPS = (
    ("Requirement", "frozen, SHA-256"),
    ("Sizing", "ngspice"),
    ("Layout", "Magic"),
    ("Checks", "DRC twice, LVS, planted faults"),
    ("Extraction", "with and without wire resistance"),
    ("Test bench", "separate code, corners"),
)


def layout_svg(tcl: str, width: int) -> str:
    boxes = [(*map(float, m.groups()[:4]), m[5]) for m in BOX.finditer(tcl)]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    k = width / (x1 - x0)
    out = [f'<svg width="{width}" height="{k * (y1 - y0):.0f}" role="img" aria-label="layout">']
    for names, colour, opacity in LAYERS:
        for a, b, c, d, paint in boxes:
            if paint in names.split():
                pos = f'x="{k * (a - x0):.1f}" y="{k * (y1 - d):.1f}"'
                size = f'width="{k * (c - a):.1f}" height="{k * (d - b):.1f}"'
                out.append(f'<rect {pos} {size} fill="{colour}" fill-opacity="{opacity}"/>')
    scale = f'<div class="scale" style="width:{5 * k:.0f}px">5 µm</div>'
    return "".join(out) + "</svg>" + scale


def main(tcl: Path, out: Path) -> None:
    steps = "".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in STEPS)
    out.write_text(f"""<!doctype html><meta charset="utf-8"><title>scitex-eda flow</title>
<style>
body{{margin:0;width:1200px;height:584px;background:#fff;color:#1b2a3a;font:20px/1.3 Arial,sans-serif}}
ol{{list-style:none;display:flex;gap:26px;margin:0;padding:28px 24px 0}}
li{{position:relative;flex:1;border:2px solid #1b2a3a;border-radius:8px;padding:12px 10px;height:84px}}
li:last-child{{background:#1b2a3a;color:#fff}}
li:not(:last-child)::after{{content:"";position:absolute;right:-22px;top:46px;border:8px solid transparent;border-left:12px solid #1b2a3a}}
b{{display:block;font-size:20px}} span{{font-size:16px}}
.back{{margin:0 104px 0 292px;height:26px;border:2px solid #1b2a3a;border-top:0;position:relative}}
.back i{{position:absolute;left:50%;transform:translateX(-50%);top:12px;background:#fff;padding:0 10px;font-style:normal;font-size:16px;white-space:nowrap}}
.back::before{{content:"";position:absolute;left:-9px;top:-10px;border:8px solid transparent;border-bottom:12px solid #1b2a3a;border-top:0}}
.cell{{display:flex;gap:28px;align-items:center;padding:34px 24px 0}}
p{{margin:0;font-size:18px;width:440px}} .scale{{border-top:3px solid #1b2a3a;font-size:15px;margin-top:6px}}
</style>
<ol>{steps}</ol><div class="back"><i>target missed: size again with the extracted wires</i></div>
<div class="cell"><p>A 250 MHz ring oscillator that this flow generated. No shape was drawn by hand.</p>
<div>{layout_svg(tcl.read_text(), 560)}</div></div>
""")


def overview(tcl: Path, out: Path, result: Path) -> None:
    """The picture for readers who do not design circuits."""
    r = json.loads(result.read_text())
    target = next(c for c in r["after_layout"]["checks"] if c["name"] == "frequency")
    low, high = target["limit"]
    assert r["verdict"] == "pass"
    out.write_text(f"""<!doctype html><meta charset="utf-8"><title>scitex-eda overview</title>
<style>
body{{margin:0;width:1200px;height:364px;background:#fff;color:#1b2a3a;font:20px/1.4 Arial,sans-serif}}
main{{display:flex;gap:44px;padding:24px}}
section{{position:relative;border:2px solid #1b2a3a;border-radius:8px;padding:16px 18px;height:316px;box-sizing:border-box;width:300px}}
section:nth-child(2){{width:464px}}
section:not(:last-child)::after{{content:"";position:absolute;right:-34px;top:146px;border:12px solid transparent;border-left:18px solid #1b2a3a}}
h2{{font-size:22px;margin:0 0 18px}} p{{margin:0 0 10px}}
.note{{font-size:16px;margin-top:18px}} .ok{{font-weight:bold;font-size:24px;color:#2c7a4b}} .scale{{border-top:3px solid #1b2a3a;font-size:15px;margin-top:6px;white-space:nowrap}}
</style><main>
<section><h2>1. You write the goal</h2><p>“A clock signal that ticks {(low + high) / 2:.0f} million times a second, within 3 %.”</p><p class="note">A clock signal keeps the parts of a chip in step.</p></section>
<section><h2>2. The tool draws the circuit</h2>{layout_svg(tcl.read_text(), 350).replace("5 µm", "5 µm = 0.005 mm. Each colour is one layer of the chip.")}</section>
<section><h2>3. The tool tests it</h2><p>Goal: {low:.1f} to {high:.1f} million times a second</p><p>Simulated: {target["value"]:.1f} million</p><p class="ok">✓ goal met</p></section>
</main>
""")


if __name__ == "__main__":
    paths = [Path(a) for a in sys.argv[1:]]
    (overview if len(paths) == 3 else main)(*paths)
