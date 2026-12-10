"""Thin-film carrier (submount) for the chip, and the wire-bond list. Run by KLayout in batch mode:

klayout_app.exe -b -r pcb/make_carrier.py
  -> pcb/carrier/carrier.gds, carrier.png, pcb/bonds.csv

Reads ../pads.csv (chip pads) and fingers.csv (board fingers, written by make_board.py).
Coordinates are the chip's: um, origin at the chip's south-west corner, y north.

Aluminium nitride, 0.635 mm, gold on top (pattern below) and all over the back (soldered to
the cooler). The top is ground everywhere except: four 50 ohm coplanar lines from the
modulator pads to the carrier edge, an island at VEE for the receive amplifier die, the
die's two output pads, three photodiode tracks and a thermistor pad.

shortcut: the die is drawn as an outline; its bond pads are not, so the die's bonds are
listed by pad name. Place them from the amplifier's datasheet when the die is chosen.
shortcut: bond length = straight distance + LOOP, inductance = NH_PER_MM x length (x 0.6
for two wires side by side): rules of thumb, replace with a 3D field solution.
"""
import csv
import math
import os

import pya

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "carrier")
os.makedirs(OUT, exist_ok=True)

# --- geometry, um -----------------------------------------------------------------
CHIP = (6650.0, 2600.0)                       # cleaved length, width
X_W, X_E, Y_S, Y_N = -1600.0, 6600.0, -800.0, 3400.0      # carrier: 0.2 mm inside the board notch, 50 um short of the facet
BOARD_S, BOARD_N, BOARD_W = -1000.0, 3600.0, -1800.0      # board edges around the notch
FINGER_L = 1000.0
RIM = 50.0                                    # gold pulled back from the carrier edge (dicing)
ISO = 50.0                                    # gap around every signal shape that is not a 50 ohm line
# 50 ohm grounded coplanar line on 0.635 mm AlN (er 8.8), 3 um gold, from
# cpw_fieldsolve.impedance(w, gap, 400, substrate=635, carrier=True, metal=3) with EPS = 8.8:
W_CHIP, GAP_CHIP = 80.0, 36.0                 # at the chip end (the chip's pads are 80 wide on 125 pitch)
W_EDGE, GAP_EDGE = 200.0, 86.0                # at the carrier edge (room for two wires)
LINE = (60.0, 60.0)                           # line ends this far from the chip edge and from the carrier edge
DIE = (-1110.0, 1330.0, 1040.0, 870.0)        # receive amplifier die: x, y, length, width; input corner next to PD1
ISLAND = (-1200.0, 1300.0, -40.0, 2250.0)     # VEE metal under the die
WEST_PAD = (-1550.0, -1300.0)                 # x range of the pads on the west edge
TRACK = 80.0
Z_CHIP, Z_DIE = 350.0, 203.0                  # top surfaces above the carrier top; the board top is level with the carrier top
LOOP, NH_PER_MM = 200.0, 1.0

with open(os.path.join(HERE, "..", "pads.csv")) as f:
    pads = [dict(r, x=float(r["x_um"]), y=float(r["y_um"])) for r in csv.DictReader(f)]
with open(os.path.join(HERE, "fingers.csv")) as f:
    fingers = [dict(r, x=1000 * float(r["x_mm"]), y=1000 * float(r["y_mm"])) for r in csv.DictReader(f)]
assert len(pads) == 38 and len(fingers) == 43

ly = pya.Layout()
ly.dbu = 0.001
top = ly.create_cell("carrier")
L_OUT, L_GOLD, L_PART, L_TEXT, L_WIRE = (ly.layer(i, 0) for i in (1, 2, 3, 4, 5))
box = lambda x0, y0, x1, y1: pya.Region(pya.DBox(x0, y0, x1, y1).to_itype(ly.dbu))
poly = lambda pts: pya.Region(pya.DPolygon([pya.DPoint(x, y) for x, y in pts]).to_itype(ly.dbu))
grow = lambda region, d: region.sized(int(round(d / ly.dbu)))
signal, keepout, bonds = pya.Region(), pya.Region(), []


def label(s, x, y, h=90.0):
    top.shapes(L_TEXT).insert(pya.TextGenerator.default_generator().text(s, ly.dbu, h).moved(int(x / ly.dbu), int(y / ly.dbu)))


def bond(name, a, b, za, zb, wires=1, note=""):
    """A wire from a (x, y) at height za to b at zb; returns its length in um."""
    length = math.dist(a, b) if za == zb else math.hypot(math.dist(a, b), za - zb)
    length += LOOP
    bonds.append((name, a[0], a[1], b[0], b[1], wires, length / 1000, NH_PER_MM * length / 1000 * (0.6 if wires == 2 else 1), note))
    top.shapes(L_WIRE).insert(pya.DPath([pya.DPoint(*a), pya.DPoint(*b)], 25.0 * wires))
    return length


def shape(region, gap=ISO):
    global signal, keepout
    signal += region
    keepout += grow(region, gap)


# --- the four modulator lines -------------------------------------------------------
rf_report = {}
for p in (p for p in pads if p["kind"] == "RF"):
    south = p["y"] < CHIP[1] / 2
    f = min((f for f in fingers if f["name"] == p["name"]), key=lambda f: abs(f["x"] - p["x"]))
    sgn = -1 if south else 1
    y0 = (0 if south else CHIP[1]) + sgn * LINE[0]                    # chip end
    y1 = (Y_S if south else Y_N) - sgn * LINE[1]                      # carrier-edge end
    taper = lambda w0, w1: [(p["x"] - w0 / 2, y0), (p["x"] + w0 / 2, y0), (f["x"] + w1 / 2, y1), (f["x"] - w1 / 2, y1)]
    signal += poly(taper(W_CHIP, W_EDGE))
    keepout += poly(taper(W_CHIP + 2 * GAP_CHIP, W_EDGE + 2 * GAP_EDGE))
    y_fing = f["y"] - sgn * (FINGER_L / 2 - 150)                      # 150 um in from the finger's near end
    total = bond(p["name"] + " chip-carrier", (p["x"], p["y"]), (p["x"] + (f["x"] - p["x"]) * 0.08, y0 + sgn * 60), Z_CHIP, 0, wires=2)
    total += bond(p["name"] + " carrier-board", (f["x"], y1 - sgn * 60), (f["x"], y_fing), 0, 0, wires=2)
    rf_report[p["name"]] = total / 1000
    for g in (g for g in pads if g["name"] == p["name"] + " G"):       # grounds: chip pad to the carrier ground beside the line, on to the board
        gf = next(q for q in fingers if q["name"] == g["name"] and (q["x"] > f["x"]) == (g["x"] > p["x"]))     # the ground finger on the same side of the signal as the pad
        bond(g["name"] + " chip-carrier", (g["x"], g["y"]), (g["x"] + (g["x"] - p["x"]) * 0.3, y0 + sgn * 60), Z_CHIP, 0)
        bond(g["name"] + " carrier-board", (gf["x"], y1 - sgn * 60), (gf["x"], y_fing), 0, 0)

# --- receive amplifier die at PD1, its island and output pads --------------------------
island = box(*ISLAND)
west = {f["name"]: f for f in fingers if f["side"] == "W" and f["name"] != "G"}
vee = west["VEE"]
island += box(ISLAND[0], vee["y"] - 100, ISLAND[0] + 200, ISLAND[1]) + box(WEST_PAD[0], vee["y"] - 100, ISLAND[0] + 200, vee["y"] + 100)
shape(island)
pd = {p["name"]: p for p in pads if p["name"].startswith("PD")}
die_in = (DIE[0] + DIE[2] - 70, DIE[1] + 90)                       # the die's input pad sits in this corner (datasheet)
bond("PD1 to amplifier IN", (pd["PD1"]["x"], pd["PD1"]["y"]), die_in, Z_CHIP, Z_DIE, note="keep under 0.5 nH")
for name, corner in (("RX P", (DIE[0] + 130, DIE[1] + DIE[3] - 90)), ("RX N", (DIE[0] + 130, DIE[1] + 90))):
    f = west[name]
    shape(box(WEST_PAD[0], f["y"] - 100, WEST_PAD[1], f["y"] + 100), GAP_EDGE)
    bond(name + " amplifier-carrier", corner, (WEST_PAD[1] - 60, f["y"]), Z_DIE, 0, wires=2, note="amplifier OUT+" if name == "RX P" else "amplifier OUT-")
    bond(name + " carrier-board", (WEST_PAD[0] + 60, f["y"]), (f["x"] + FINGER_L / 2 - 150, f["y"]), 0, 0, wires=2)
bond("VEE carrier-board", (WEST_PAD[0] + 60, vee["y"]), (vee["x"] + FINGER_L / 2 - 150, vee["y"]), 0, 0)
bond("amplifier GND pads to island (VEE)", (DIE[0] + 60, DIE[1] + 435), (DIE[0] - 40, DIE[1] + 435), Z_DIE, 0, note="die GND pads and die back are at VEE")
bond("amplifier VCC pads to carrier ground", (DIE[0] + 400, DIE[1] + DIE[3] - 60), (DIE[0] + 400, ISLAND[3] + 120), Z_DIE, 0, note="VCC_IN, VCC_OUT; the die's VCC is the system ground")
for f in (f for f in fingers if f["side"] == "W" and f["name"] == "G"):
    bond("G carrier-board", (WEST_PAD[0] + 60, f["y"]), (f["x"] + FINGER_L / 2 - 150, f["y"]), 0, 0)

# --- the other three photodiodes: track to the west edge, the eastmost turning first -------
for k, name in enumerate(("PD2", "PD3", "PD4")):
    p, f, x_turn = pd[name], west[name], -590.0 + 130 * k
    half = TRACK / 2
    shape(box(-260, p["y"] - half, -60, p["y"] + half) + box(x_turn - half, p["y"] - half, -60, p["y"] + half)
          + box(x_turn - half, min(p["y"], f["y"]) - half, x_turn + half, max(p["y"], f["y"]) + half)
          + box(WEST_PAD[0], f["y"] - half, x_turn + half, f["y"] + half) + box(WEST_PAD[0], f["y"] - 100, WEST_PAD[1], f["y"] + 100))
    bond(name + " chip-carrier", (p["x"], p["y"]), (-130, p["y"]), Z_CHIP, 0)
    bond(name + " carrier-board", (WEST_PAD[0] + 60, f["y"]), (f["x"] + FINGER_L / 2 - 150, f["y"]), 0, 0)

# --- thermistor pad (0402 between this pad and ground) and the direct DC bonds ---------------
NTC = (-900.0, 2800.0, -600.0, 3200.0)
shape(box(*NTC))
for p in (p for p in pads if p["kind"] == "DC" and not p["name"].startswith("PD")):
    f = next(f for f in fingers if f["name"] == p["name"])
    sgn = -1 if f["side"] == "S" else 1
    bond(p["name"] + " chip-board", (p["x"], p["y"]), (f["x"], f["y"] - sgn * (FINGER_L / 2 - 150)), Z_CHIP, 0)

ground = box(X_W + RIM, Y_S + RIM, X_E - RIM, Y_N - RIM) - keepout
gold = (ground + signal).merged()
assert (ground & signal).is_empty(), "a signal shape touches the ground"
assert gold.count() == 1 + 4 + 1 + 2 + 3 + 1, "expected ground, 4 lines, island, 2 outputs, 3 photodiode tracks, thermistor pad: got %d shapes" % gold.count()
assert (signal - box(X_W + RIM, Y_S + RIM, X_E - RIM, Y_N - RIM)).is_empty(), "a signal shape leaves the carrier"
assert (grow(signal, 20) & grow(signal, 20)).merged().count() == signal.merged().count(), "two signal shapes closer than 40 um"
top.shapes(L_GOLD).insert(gold)
top.shapes(L_OUT).insert(pya.DPath([pya.DPoint(x, y) for x, y in ((X_W, Y_S), (X_E, Y_S), (X_E, Y_N), (X_W, Y_N), (X_W, Y_S))], 10.0))
for name, (x, y, dx, dy) in (("chip 6.65 x 2.6, 0.35 thick", (0, 0, *CHIP)), ("receive amplifier die", DIE),
                             ("100 nF 0201", (-800, ISLAND[3] - 250, 300, 600)), ("NTC 0402", (NTC[2] - 250, NTC[1] + 150, 1000, 500))):
    top.shapes(L_PART).insert(pya.DPath([pya.DPoint(*q) for q in ((x, y), (x + dx, y), (x + dx, y + dy), (x, y + dy), (x, y))], 8.0))
label("InP chip (die-attached to ground)", 2200, 1250, 110)
label("TIA", DIE[0] + 380, DIE[1] + 390)
label("VEE", ISLAND[0] + 30, vee["y"] - 45)
label("NTC", NTC[0] + 30, NTC[1] + 150)
label("carrier rev A   AlN 8.20 x 4.20 x 0.635 mm   gold 3 um, back fully metallised", X_W, Y_N + 120, 120)
label("50 ohm lines: 80 / 36 um at the chip, 200 / 86 um at the edge", X_W, Y_S - 240, 120)
ly.write(os.path.join(OUT, "carrier.gds"))

with open(os.path.join(HERE, "bonds.csv"), "w") as f:
    f.write("bond,x1_um,y1_um,x2_um,y2_um,wires,length_mm,inductance_nH,note\n")
    f.writelines("%s,%.0f,%.0f,%.0f,%.0f,%d,%.2f,%.2f,%s\n" % b for b in bonds)

view = pya.LayoutView()
view.show_layout(ly, False)
view.clear_layers()
for layer, colour, pattern, width in ((2, 0xD4A017, 0, 1), (1, 0xFFFFFF, 1, 2), (3, 0x40C0FF, 1, 2), (5, 0xFF5050, 0, 1), (4, 0xFFFFFF, 0, 1)):
    lp = pya.LayerProperties()
    lp.source = "%d/0" % layer
    lp.fill_color = lp.frame_color = colour
    lp.dither_pattern, lp.width = pattern, width
    view.insert_layer(view.end_layers(), lp)
view.max_hier()
view.zoom_fit()
view.save_image(os.path.join(OUT, "carrier.png"), 2600, 1500)

direct = [b for b in bonds if b[0].endswith("chip-board")]
print("bonds: %d wires in %d entries; longest direct DC bond %.2f mm (%s)" % (sum(b[5] for b in bonds), len(bonds), max(b[6] for b in direct), max(direct, key=lambda b: b[6])[0]))
for name, total in rf_report.items():
    hops = [b for b in bonds if b[0].startswith(name + " c")]
    print("%-8s chip-carrier %.2f mm, carrier-board %.2f mm, two wires each: %.2f nH in series" % (name, hops[0][6], hops[1][6], sum(b[7] for b in hops)))
print("PD1 to amplifier: %.2f mm, %.2f nH" % next((b[6], b[7]) for b in bonds if b[0].startswith("PD1")))
print("OK:", OUT)
