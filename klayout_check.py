"""Short-circuit check and PNG render, run by KLayout in batch mode.

klayout_app.exe -b -r klayout_check.py -rd gds=<full path .gds> -rd lyp=<full path demofab .lyp> -rd png=<full path .png>

Every net ends on one pad in the cell "routing" (DC and RF metal count as one
conductor, RF ground pads as nets of their own), so the number of separate
metal shapes must equal the number of pads, less the pads joined on purpose
(JOINED): fewer means two nets touch, more means a track or contact that reaches
no pad. The routed tracks must also stay
off every waveguide and trench layer, except the one declared crossing (CROSSING); waveguides inside black-box blocks are not
drawn, so those cannot be checked.
"""
import pya

METAL = [(10, 0), (11, 0)]   # demofab MetalDC, MetalRF
JOINED = 1   # the track-resistance test R1-R2 is one track between two pads
CROSSING = 2   # the receive amplifier's track over "TX1 out": one overlap each on Deep and DeepTrench
OPTICAL = [(1, 0), (2, 0), (3, 0), (4, 0)]   # Shallow, ShallowTrench, Deep, DeepTrench


ly = pya.Layout()
ly.read(gds)
def metal(cell):
    region = pya.Region()
    for l in METAL:
        region += pya.Region(cell.begin_shapes_rec(ly.layer(*l)))
    return region.merged()


pads = sum(ly.cell(i.cell_index).name.startswith(("pad_dc", "pad_rf")) for i in ly.cell("routing").each_inst())
# The cell "marks" holds the chip label and alignment crosses: metal that is meant to
# float. Its shapes are expected on top of the pads' nets; if one touched a net the
# total would come out lower. It must stay off the waveguides like the tracks.
marks = metal(ly.cell("marks"))
shapes = metal(ly.top_cell()).count() - marks.count()
tracks = metal(ly.cell("routing")) + marks
crossings = sum((pya.Region(ly.top_cell().begin_shapes_rec(ly.layer(*l))) & tracks).count() for l in OPTICAL)
print("separate metal shapes: %d, bond pads: %d (%d joined on purpose), track-over-waveguide overlaps: %d" % (shapes, pads, JOINED, crossings))

# Render without the PDK's own block-name annotations (they overlap each other);
# the chip's labels, drawn in the top cell and in "routing", stay.
names = ly.layer(21, 0)   # demofab BBtext
for cell in ly.each_cell():
    if cell.name not in (ly.top_cell().name, "routing", "marks"):
        cell.shapes(names).clear()
view = pya.LayoutView()
view.show_layout(ly, False)
view.load_layer_props(lyp)
view.max_hier()
view.set_config("text-visible", "false")
view.zoom_fit()
view.save_image(png, 2600, 1300)

if shapes + JOINED != pads or crossings != CROSSING:
    print("FAIL: two nets touch, some metal reaches no pad, or a track crosses a waveguide it should not")
    pya.Application.instance().exit(1)
print("OK: %d separate nets, no shorts, only the declared track over a waveguide" % shapes)
