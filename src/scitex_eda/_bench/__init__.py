"""Independent test benches: netlist file, port list and requirement in, measured values out.

These modules never import a topology, a layout generator or a sizing module, and they use other
stimuli than the sizing step. A bench therefore cannot repeat a mistake of the design code.
"""
