"""Generate the chip breakout board for KiCad 10 from the chip's pad map.

Run with KiCad's own Python:  "<KiCad>/bin/python" pcb/make_board.py
  -> pcb/photodemo01.kicad_pcb (+ .kicad_pro with the design rules)

The board holds the chip on its carrier in an edge notch (facet and ferrule face
east), wire-bond fingers for all 37 pads, four 50 ohm lines to edge-mount SMA
connectors, and pin headers for every DC net. The drive electronics of
docs/hardware.md are not on this board.

shortcut: there is no schematic; the nets are the pad names in ../pads.csv and this
script is the source of the board. Draw a schematic when electronics are added.
"""
import csv
import json
import os

import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "photodemo01.kicad_pcb")
FOOTPRINTS = os.environ.get("KICAD10_FOOTPRINT_DIR", r"C:\Program Files\KiCad\10.0\share\kicad\footprints")

# --- geometry, mm (KiCad: x right, y down) -------------------------------------
X_W, X_E, Y_N, Y_S = 36.0, 70.0, 0.0, 60.0           # board edges
NOTCH_X, NOTCH_N, NOTCH_S = 62.0, 27.7, 32.3         # notch for the carrier, open to the east
CHIP_X, CHIP_Y = 63.0, 31.3                          # chip origin (its south-west corner) on the board
Y_MID = (NOTCH_N + NOTCH_S) / 2
EDGE = 0.3                                           # copper to board edge
FINGER, FINGER_L, PITCH = 0.2, 1.0, 0.45             # bond finger width, length, pitch
TRACK, CLEAR = 0.15, 0.15                            # DC track width, copper clearance
# 50 ohm grounded coplanar line on the 0.2 mm outer dielectric (FR-4, er 4.3, 35 um copper):
# width for gap 0.25 mm from cpw_fieldsolve.impedance(w, 250, 2000, substrate=200, carrier=True, metal=35), EPS = 4.3
W_RF, GAP_RF = 0.33, 0.25
VIA, DRILL = 0.5, 0.25
HDR = 1.27                                           # header pitch
Y_VIA, Y_HDR, X_SLOT0, RF_SLOT = 48.0, 50.0, 47.5, 2.5   # south side; the north side is mirrored
SMA_X = (52.5, 62.5)                                 # 10 mm apart: room for a spanner
STUB = 0.5                                           # straight run off a finger before the fan-out turns
SMA_PAD = 1.6                                        # SMA footprint origin to board edge

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
PAGE = (40.0, 45.0)                                      # where the board sits inside the A4 drawing frame
pt = lambda x, y: VECTOR2I(mm(x + PAGE[0]), mm(y + PAGE[1]))
xy = lambda pad: (pcbnew.ToMM(pad.GetPosition().x) - PAGE[0], pcbnew.ToMM(pad.GetPosition().y) - PAGE[1])
nets = {}


def net(name):
    if name not in nets:
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    return nets[name]


def line(a, b, layer, width=0.1):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetLayer(layer); s.SetWidth(mm(width))
    board.Add(s)


def track(a, b, name, layer=F, width=TRACK):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetLayer(layer); t.SetWidth(mm(width)); t.SetNet(net(name))
    board.Add(t)


def via(p, name, size=VIA, drill=DRILL):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(*p)); v.SetWidth(F, mm(size)); v.SetDrill(mm(drill)); v.SetNet(net(name)); v.SetLayerPair(F, B)
    board.Add(v)


def text(s, p, size=0.8, angle=0, layer=pcbnew.F_SilkS, justify=pcbnew.GR_TEXT_H_ALIGN_LEFT):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(pt(*p)); t.SetLayer(layer)
    t.SetTextSize(VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * 0.15))
    t.SetTextAngleDegrees(angle); t.SetHorizJustify(justify)
    board.Add(t)


def place(lib, name, ref, p, angle=0):
    fp = pcbnew.FootprintLoad(os.path.join(FOOTPRINTS, lib + ".pretty"), name)
    assert fp, "footprint %s:%s not found in %s" % (lib, name, FOOTPRINTS)
    fp.SetReference(ref); fp.SetPosition(pt(*p)); fp.SetOrientationDegrees(angle)
    fp.SetValue("SMA edge-launch jack" if "SMA" in name else "M3 hole" if "Mounting" in name else name.split("_")[1] + " header " + name.split("_P")[1].split("_")[0])
    fp.Value().SetVisible(False)                              # keeps the drawings readable
    if "SMA" in name:
        fp.SetFPID(pcbnew.LIB_ID("photodemo01", "SMA_edge_launch_1.6mm"))    # generic name in the outputs; any equivalent jack fits
        fp.SetLibDescription("SMA edge-launch jack for a 1.6 mm board"); fp.SetKeywords("SMA edge launch")
    board.Add(fp)
    return fp


def header(ref, names, first, vertical=False, pitch=HDR, lib="Connector_PinHeader_1.27mm", label_dy=1.6):
    """Pin header whose pins, in increasing x (or y), carry `names`, the first pin at `first`."""
    fp = place(lib, "PinHeader_1x%02d_P%.2fmm_Vertical" % (len(names), pitch), ref, first, 0 if vertical else 90)
    key = (lambda pad: pad.GetPosition().y) if vertical else (lambda pad: pad.GetPosition().x)
    pads = sorted(fp.Pads(), key=key)
    fp.Move(pt(first[0], first[1]) - pads[0].GetPosition())       # whichever way the library pin 1 ended up
    for pad, name in zip(sorted(fp.Pads(), key=key), names):
        pad.SetNet(net(name))
        x, y = xy(pad)
        if vertical:
            text(name, (x - pitch - 0.2, y), justify=pcbnew.GR_TEXT_H_ALIGN_RIGHT)
        else:
            text(name, (x, y + label_dy), angle=90, justify=pcbnew.GR_TEXT_H_ALIGN_RIGHT if label_dy > 0 else pcbnew.GR_TEXT_H_ALIGN_LEFT)
    return fp


# --- outline and reference drawing --------------------------------------------
outline = [(X_W, Y_N), (X_E, Y_N), (X_E, NOTCH_N), (NOTCH_X, NOTCH_N), (NOTCH_X, NOTCH_S), (X_E, NOTCH_S), (X_E, Y_S), (X_W, Y_S)]
for a, b in zip(outline, outline[1:] + outline[:1]):
    line(a, b, pcbnew.Edge_Cuts)
chip = [(CHIP_X, CHIP_Y), (CHIP_X + 6.7, CHIP_Y), (CHIP_X + 6.7, CHIP_Y - 2.6), (CHIP_X, CHIP_Y - 2.6)]
carrier = [(NOTCH_X + 0.2, NOTCH_S - 0.2), (X_E, NOTCH_S - 0.2), (X_E, NOTCH_N + 0.2), (NOTCH_X + 0.2, NOTCH_N + 0.2)]
for shape in (chip, carrier):
    for a, b in zip(shape, shape[1:] + shape[:1]):
        line(a, b, pcbnew.Dwgs_User)
text("notch: chip 6.7 x 2.6 on its carrier,\nferrule to the east", (X_E + 2.0, Y_MID + 6.0), 1.0, layer=pcbnew.Dwgs_User)

# --- chip site: one footprint holding every bond finger -------------------------
with open(os.path.join(HERE, "..", "pads.csv")) as f:
    pads = [dict(r, x=float(r["x_um"]) / 1000, y=float(r["y_um"]) / 1000) for r in csv.DictReader(f)]
assert len(pads) == 37
netname = lambda pad: "GND" if pad["kind"] == "RF ground" else pad["name"].replace(" ", "_")
site = pcbnew.FOOTPRINT(board)
site.SetReference("U1"); site.Reference().SetVisible(False); site.SetValue("InP_TRX_demo_revA"); site.SetPosition(pt(CHIP_X, CHIP_Y))
board.Add(site)


bond = {}


def finger(pad, centre, vertical):
    p = pcbnew.PAD(site)
    p.SetShape(pcbnew.PAD_SHAPE_RECT); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetLayerSet(p.SMDMask())
    p.SetSize(VECTOR2I(mm(FINGER), mm(FINGER_L)) if vertical else VECTOR2I(mm(FINGER_L), mm(FINGER)))
    p.SetPosition(pt(*centre)); p.SetNumber(pad["name"]); p.SetNet(net(netname(pad)))
    bond[pad["name"]] = ((centre[0] - CHIP_X - pad["x"]) ** 2 + (centre[1] - CHIP_Y + pad["y"]) ** 2) ** 0.5   # pad to finger centre, in plan
    site.Add(p)


def edge_row(row, south):
    """Fingers, fan-out, vias, headers and RF lines for the pads on one long chip edge."""
    row = sorted(row, key=lambda pad: pad["x"])
    sgn = 1 if south else -1
    y = lambda d: Y_MID + sgn * (d - Y_MID)                       # mirror a south-side y for the north side
    span = PITCH * (len(row) - 1)
    x0 = min(CHIP_X + sum(pad["x"] for pad in row) / len(row), X_E - EDGE - FINGER - span / 2) - span / 2
    y_fing = NOTCH_S + EDGE + FINGER_L / 2
    y_end = y_fing + FINGER_L / 2
    slot, groups, sma = X_SLOT0, [[]], iter(SMA_X)
    for i, pad in enumerate(row):
        xf, name = x0 + PITCH * i, netname(pad)
        finger(pad, (xf, y(y_fing)), vertical=True)
        if pad["kind"] == "RF ground":                           # no room for the pour here: a via to the planes
            track((xf, y(y_fing)), (xf, y(y_end + 0.25)), name)
            via((xf, y(y_end + 0.25)), name, size=0.4, drill=0.2)
            continue
        rf = pad["kind"] == "RF"
        start = (xf, y(y_end + STUB + (0.2 if rf else 0)))       # the wider RF track turns a little later
        track((xf, y(y_fing)), start, name)
        if rf:
            if groups[-1]:
                groups.append([])
                slot += 1.5                                      # keep the header clear of the RF line
            xs = slot + RF_SLOT / 2
            slot += RF_SLOT
            end = (next(sma), y(Y_S - SMA_PAD))
            track(start, (xs, y(Y_VIA)), name, width=W_RF)
            track((xs, y(Y_VIA)), end, name, width=W_RF)
            fp = place("Connector_Coaxial", "SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount", "J%d" % (len(board.GetFootprints()) + 1), end, -90 if south else 90)
            for p in fp.Pads():
                p.SetNet(net(name if p.GetNumber() == "1" else "GND"))
            fp.Reference().SetVisible(False)                    # the net name beside it is the label
            text(name, (end[0] + 5.0, y(Y_S - 0.7)), 0.9, angle=90, justify=pcbnew.GR_TEXT_H_ALIGN_LEFT if south else pcbnew.GR_TEXT_H_ALIGN_RIGHT)
            for k in range(4):                                   # ground via fence beside the line
                t = 0.4 + 0.1 * k
                cx, cy = xs + (end[0] - xs) * t, Y_VIA + (Y_S - SMA_PAD - Y_VIA) * t
                for side in (-1, 1):
                    via((cx + side * (W_RF / 2 + GAP_RF + VIA / 2 + 0.25), y(cy)), "GND")
            continue
        if len(groups) > 1 and not groups[-1]:
            slot += 1.0
        track(start, (slot, y(Y_VIA)), name)
        via((slot, y(Y_VIA)), name)
        track((slot, y(Y_VIA)), (slot, y(Y_HDR)), name, layer=B)
        groups[-1].append((slot, name))
        slot += HDR
    for k, group in enumerate(g for g in groups if g):           # the west header carries the ground pin
        names, first = [n for _, n in group], group[0][0]
        header("J%d" % (len(board.GetFootprints()) + 1), names if k else ["GND"] + names, (first if k else first - HDR, y(Y_HDR)), label_dy=1.6 * sgn)


edge_row([pad for pad in pads if pad["y"] < 0.4], south=True)
edge_row([pad for pad in pads if pad["y"] > 2.0], south=False)

west = sorted((pad for pad in pads if 0.4 <= pad["y"] <= 2.0), key=lambda pad: -pad["y"])   # north to south on the board
assert len(west) == 4 and all(pad["x"] < 0.4 for pad in west)
X_PD = 50.0
for i, pad in enumerate(west):
    yf = CHIP_Y - sum(p["y"] for p in west) / 4 + PITCH * (i - 1.5)
    xf = NOTCH_X - EDGE - FINGER_L / 2
    finger(pad, (xf, yf), vertical=False)
    track((xf - FINGER_L / 2 + FINGER / 2, yf), (X_PD, Y_MID + HDR * (i - 2)), netname(pad))
header("J%d" % (len(board.GetFootprints()) + 1), [netname(pad) for pad in west] + ["GND"], (X_PD, Y_MID - 2 * HDR), vertical=True)

# Cooler and thermistor: their leads solder into one row, the cable to the controller plugs onto the other.
tec = place("Connector_PinHeader_2.54mm", "PinHeader_2x04_P2.54mm_Vertical", "J%d" % (len(board.GetFootprints()) + 1), (37.9, Y_MID - 3.81))
rows = sorted(tec.Pads(), key=lambda pad: (pad.GetPosition().y, pad.GetPosition().x))
for i, name in enumerate(("TEC+", "TEC-", "NTC", "GND")):
    ends = [xy(pad) for pad in rows[2 * i:2 * i + 2]]
    for pad in rows[2 * i:2 * i + 2]:
        pad.SetNet(net(name))
    track(ends[0], ends[1], name, width=1.0)                  # the cooler takes up to 1.5 A
    text(name, (ends[1][0] + 1.4, ends[1][1]))
for i, p in enumerate(((39.5, 3.5), (39.5, 56.5), (47.0, 20.0), (47.0, 40.0))):
    place("MountingHole", "MountingHole_3.2mm_M3", "H%d" % (i + 1), p).Reference().SetVisible(False)
text("photoDemo01 rev A", (37.4, 53.5), 1.2, angle=90)

# --- ground on all four layers ---------------------------------------------------
for layer in (F, IN1, IN2, B):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(net("GND")); z.SetLocalClearance(mm(GAP_RF)); z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    poly = z.Outline(); poly.NewOutline()
    for x, yy in ((X_W, Y_N), (X_E, Y_N), (X_E, Y_S), (X_W, Y_S)):
        poly.Append(pt(x, yy))
    board.Add(z)

# --- dimensions for the fabrication drawing ---------------------------------------
for a, b, h in (((X_W, Y_S), (X_E, Y_S), 6.0), ((X_W, Y_N), (X_W, Y_S), 6.0), ((NOTCH_X, Y_N), (X_E, Y_N), -5.0)):
    d = pcbnew.PCB_DIM_ALIGNED(board, pcbnew.PCB_DIM_ALIGNED_T)
    d.SetStart(pt(*a)); d.SetEnd(pt(*b)); d.SetHeight(mm(h)); d.SetLayer(pcbnew.Dwgs_User)
    d.SetUnits(pcbnew.EDA_UNITS_MM); d.SetPrecision(pcbnew.DIM_PRECISION_X_XX); d.Update()
    board.Add(d)

NOTES = """FABRICATION NOTES
1. 4 copper layers, finished thickness 1.6 mm, FR-4 (er 4.3 at 10 GHz assumed), Tg >= 170 C.
2. Copper 35 um on all layers. Dielectric L1-L2 and L3-L4: 0.20 mm. Core L2-L3: remainder.
3. Impedance: 50 ohm +/-10 % grounded coplanar on L1, width 0.33 mm, gap 0.25 mm, reference L2.
4. Finish ENEPIG, wire-bondable (gold wire) on the bond fingers beside the notch.
5. Solder mask both sides, none on the bond fingers. Legend white, top only.
6. Minimum track and gap 0.15 mm, minimum drill 0.20 mm.
7. Notch: 8.00 mm deep from the east edge, 4.60 mm wide, 27.70 mm from the north and from the south edge.
   Routed; inside corner radius 0.5 mm maximum.
8. Drill sizes and counts: see the drill maps in fab/."""
text(NOTES, (76.0, 4.0), 1.3, layer=pcbnew.Dwgs_User)
ds = board.GetDesignSettings()
ds.SetAuxOrigin(pt(X_W, Y_S))                                # drill and placement files count from the south-west corner
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
title = board.GetTitleBlock()
title.SetTitle("photoDemo01 chip breakout board"); title.SetRevision("A"); title.SetDate("2026-12-10")
title.SetComment(0, "Generated by pcb/make_board.py from pads.csv")
# shortcut: KiCad's Python cannot set the layer stack, so the notes above are the stack specification; enter it in Board Setup before using KiCad's own impedance tools.
ds.m_MinClearance, ds.m_TrackMinWidth, ds.m_CopperEdgeClearance = mm(CLEAR), mm(TRACK), mm(EDGE)
pcbnew.SaveBoard(OUT, board)

# The design rules live in the project file. Stack: 1.6 mm, 4 layers, 0.2 mm outer dielectric, ENEPIG.
rules = {"min_clearance": CLEAR, "min_track_width": TRACK, "min_copper_edge_clearance": EDGE, "min_via_diameter": 0.4,
         "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.1, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25}
# The footprints live in the board file, so the check against installed libraries is switched off.
project = {"board": {"design_settings": {"rules": rules, "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore"}}},
           "net_settings": {"classes": [{"name": "Default", "clearance": CLEAR, "track_width": TRACK, "via_diameter": VIA, "via_drill": DRILL}]},
           "meta": {"filename": "photodemo01.kicad_pro", "version": 3}}
with open(OUT.replace(".kicad_pcb", ".kicad_pro"), "w") as f:
    json.dump(project, f, indent=1)
# Edge-mount connector pads reach the board edge by design.
with open(OUT.replace(".kicad_pcb", ".kicad_dru"), "w") as f:
    f.write('(version 1)\n(rule "edge-launch connector pads"\n  (condition "A.memberOfFootprint(\'J*\') && A.Type == \'Pad\' && A.Pad_Type == \'SMD\'")\n  (constraint edge_clearance (min 0mm)))\n')
rf = {name: round(length, 2) for name, length in bond.items() if name.startswith("RF")}
print("bond wire length in plan: longest %.2f mm (%s); RF pads %s" % (max(bond.values()), max(bond, key=bond.get), rf))
length = {}
for t in board.GetTracks():
    if t.GetNetname().startswith("RF") and t.Type() == pcbnew.PCB_TRACE_T:
        length[t.GetNetname()] = length.get(t.GetNetname(), 0) + pcbnew.ToMM(t.GetLength())
print("RF line lengths, mm:", {k: round(v, 1) for k, v in length.items()})
print("OK:", OUT, "- %d nets, %d footprints, %d tracks and vias" % (len(nets), len(board.GetFootprints()), len(board.GetTracks())))
