"""Chip layout -> layer groups as convex polygons (µm), for the 3D view (images/render_chip.py). Run by KLayout:

    klayout_app -b -r images/export_chip.py -rd gds=<full path>/inp_blocks.gds -rd dest=<full path>/images/_build/chip_layers.json

Waveguides inside the PDK's black boxes are not drawn; their icon layers (datatype 20) stand in for them.
Waveguides and icons are widened by WIDEN µm on each side: at 2 µm they would be a fraction of a pixel.
"""
import json

import pya

GROUPS = {   # demofab layer, datatype
    "waveguide": [(1, 0), (3, 0)],           # Shallow, Deep: the routed waveguides
    "device": [(1, 20), (3, 20)],            # waveguide icons inside the black boxes
    "trench": [(2, 0), (4, 0)],              # etched trenches beside the waveguides
    "active": [(5, 0), (5, 20)],             # gain sections (laser, amplifiers) and photodiodes
    "metal": [(10, 0), (11, 0)],             # MetalDC, MetalRF
}

WIDEN = 2.0
ly = pya.Layout()
ly.read(gds)
top = ly.top_cell()
dbu = ly.dbu
out = {"bbox": [0, 0, 6700, 2600]}           # the die (DiceArea is offset by the scribe lane)
for name, layers in GROUPS.items():
    region = pya.Region()
    for l, d in layers:
        region += pya.Region(top.begin_shapes_rec(ly.layer(l, d)))
    pieces = []
    if name in ("waveguide", "device"):
        region = region.sized(int(WIDEN / dbu))
    for poly in region.merged().each():
        for convex in poly.decompose_convex():
            pieces.append([[round(p.x * dbu, 3), round(p.y * dbu, 3)] for p in convex.each_point()])
    out[name] = pieces
    print(name, len(pieces))
out["blocks"] = [[i.cell.name.split("_$")[0]] + [round(v, 1) for v in (i.dbbox().left, i.dbbox().bottom, i.dbbox().right, i.dbbox().top)]
                 for i in top.each_inst() if not i.cell.name.startswith(("DesignArea", "routing", "marks", "s2d", "io_"))]
with open(dest, "w") as f:
    json.dump(out, f)
