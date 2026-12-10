"""Place and route the controller board from circuit.py, then let KiCad check it.

    <KiCad>/bin/python.exe controller/make_board.py

Placement: block by block as the schematic pages, parts in the order circuit.py lists them. Routing: a small
grid router written here (no autorouter is installed): ground and 3.3 V are inner planes reached by a via per
pad, everything else is searched on the two outer layers. Rev A, never built: review before ordering.
"""
import heapq
import json
import os
import subprocess
import sys
import time

import numpy as np
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circuit
import kisym

HERE = circuit.HERE
OUT = os.path.join(HERE, "controller.kicad_pcb")
KICAD_CLI = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu

# --- rules (mm) -----------------------------------------------------------------------------------
TRACK, FAT, CLEAR, EDGE, VIA, DRILL = 0.15, 0.5, 0.15, 0.3, 0.5, 0.25
G = 0.1                                                   # routing grid
SLACK = 0.04                                              # a diagonal step passes this far from the nearest grid point
CHANNEL = 1.6                                             # between blocks: room for the supply tracks
GAP = 0.8                                                 # between part outlines: room for a via beside a pad
PLANES = {"GND": IN1, "+3V3": IN2}
FAT_NETS = ["+12V", "VIN_RAW", "V5", "V6", "V5_SW", "V6_SW", "+5VA", "VQA", "VQB", "VQC", "VNEG", "VEE", "TEC+", "TEC-", "TEC_CS", "TEC_LX1", "TEC_LX2"]

# --- outline: page coordinates shared with the chip board, so the sockets land on its headers --------
X0, Y0, X1, Y1 = -24.0, 10.0, 110.0, 140.0
BODY, TONGUE = (X0, 10.0, 74.0, 140.0), (74.0, 53.0, 110.0, 97.0)     # the tongue lies over the chip board, between its connector rows
WINDOW, CABLE = (96.0, 64.0, 110.0, 86.0), (74.9, 67.0, 83.4, 83.0)    # open over the chip and fibre; hole for the cooler cable down to J13
OUTLINE = [(X0, 10), (74, 10), (74, 53), (110, 53), (110, 64), (96, 64), (96, 86), (110, 86), (110, 97), (74, 97), (74, 140), (X0, 140)]
HOLES = [(89.0, 63.0), (89.0, 87.0), (X0 + 3.5, 136.5), (70.5, 136.5), (70.5, 13.5), (X0 + 3.5, 13.5)]     # the first two are shared with the chip board
FIXED = {"12 V 3 A": (X0 + 14.1, 47.0), "USB-C DEBUG": (X0 + 3.2, 68.0), "USB-C TARGET": (X0 + 3.2, 92.0), "cable to J13": (68.5, 71.2),
         "BOOTSEL": (X0 + 4.0, 77.5), "PROBE RESET": (X0 + 4.0, 82.0)}
LABELS = (("12 V", (X0 + 1.0, 55.0)), ("USB DEBUG", (X0 + 1.0, 61.4)), ("BOOTSEL", (X0 + 6.3, 77.5)), ("PROBE RESET", (X0 + 6.3, 82.0)), ("USB TARGET", (X0 + 1.0, 85.4)))
AREA = (X0 + 1.0, 11.0, 73.2, 139.0)                          # where the blocks go: west of the tongue, east of the connectors

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
pt = lambda x, y: VECTOR2I(mm(x), mm(y))
nets = {}


def net(name):
    if name not in nets:
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    return nets[name]


def shape(points, layer, width=0.1):
    for a, b in zip(points, points[1:] + points[:1]):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetLayer(layer); s.SetWidth(mm(width))
        board.Add(s)


def text(s, p, size=1.0, layer=pcbnew.F_SilkS, angle=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(pt(*p)); t.SetLayer(layer); t.SetTextSize(VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * 0.15))
    t.SetTextAngleDegrees(angle); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(t)


shape(OUTLINE, pcbnew.Edge_Cuts)
x0, y0, x1, y1 = CABLE
shape([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], pcbnew.Edge_Cuts)

# --- KiCad's own net names, from the schematic --------------------------------------------------------
net_file = os.path.join(HERE, "controller.net")
subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net_file, os.path.join(HERE, "controller.kicad_sch")], check=True, capture_output=True)
tree = kisym.parse(open(net_file, encoding="utf-8").read())[0]
os.remove(net_file)
pad_net = {}
for n in next(t for t in tree if isinstance(t, list) and t[0] == "nets")[1:]:
    name = next(e[1] for e in n if isinstance(e, list) and e[0] == "name").strip('"')
    for node in (e for e in n if isinstance(e, list) and e[0] == "node"):
        pad_net[(node[1][1].strip('"'), node[2][1].strip('"'))] = name

# --- footprints ------------------------------------------------------------------------------------------
parts, kicad_name = {}, {}                                # kicad_name: circuit.py net -> the schematic's name for it
for p in circuit.parts:
    lib, name = p["footprint"].split(":")
    fp = pcbnew.FootprintLoad(os.path.join(circuit.FOOTPRINTS, lib + ".pretty"), name)
    assert fp, p["footprint"] + " not found"
    pins = kisym.resolve(p)[1]
    missing = {pin[1] for pin in pins} - {q.GetNumber() for q in fp.Pads()}
    assert not missing, "%s: footprint %s has no pad %s" % (p["ref"], name, sorted(missing))
    for pin in pins:
        if pin[6]:
            kicad_name[pin[6]] = pad_net[(p["ref"], pin[1])]
    fp.SetReference(p["ref"]); fp.SetValue(p["value"]); fp.SetFPID(pcbnew.LIB_ID(lib, name))
    first = min({pin[0] for pin in pins} - {0} or {1})
    fp.SetPath(pcbnew.KIID_PATH("/%s/%s" % (kisym.uid("sheet", p["group"]), kisym.uid(p["ref"], first))))
    fp.Reference().SetLayer(pcbnew.F_Fab); fp.Reference().SetTextSize(VECTOR2I(mm(0.5), mm(0.5))); fp.Reference().SetTextThickness(mm(0.08))
    fp.Value().SetVisible(False)
    board.Add(fp)
    for q in fp.Pads():
        if (p["ref"], q.GetNumber()) in pad_net:
            q.SetNet(net(pad_net[(p["ref"], q.GetNumber())]))
    parts[p["ref"]] = (p, fp)


def yard(fp):
    """Outline of a part at its present place: (left, top, right, bottom) in mm."""
    bb = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
    if bb.GetWidth() == 0:
        bb = fp.GetBoundingBox(False)
    return ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom())


def on_grid(fp):
    """Shift by 0 or 0.05 mm so the centre lines of the narrow pads fall on the routing grid."""
    def score(dx, dy):
        s = 0
        for q in fp.Pads():
            x, y, w, h = ToMM(q.GetPosition().x) + dx, ToMM(q.GetPosition().y) + dy, q.GetBoundingBox().GetWidth(), q.GetBoundingBox().GetHeight()
            s += (w <= h and abs(x / G - round(x / G)) < 0.01) + (h <= w and abs(y / G - round(y / G)) < 0.01)
        return s
    dx, dy = max(((a, b) for a in (0, 0.05) for b in (0, 0.05)), key=lambda d: score(*d))
    fp.Move(pt(dx, dy))


def put(fp, x, y, angle=0):
    fp.SetOrientationDegrees(angle); fp.SetPosition(pt(round(x / G) * G, round(y / G) * G)); on_grid(fp)


# fixed parts: connectors on the west edge with the mouth outwards, sockets under the tongue
reserved = [(x - 3.6, y - 3.6, x + 3.6, y + 3.6) for x, y in HOLES] + [(x - 0.3, y - 0.9, x + 0.75 * len(s) + 0.5, y + 0.9) for s, (x, y) in LABELS]
for ref, (p, fp) in parts.items():
    if p["value"] in FIXED:
        x, y = FIXED[p["value"]]
        if "USB" in p["value"] or "12 V" in p["value"]:        # mouth to the west: the pads sit east of the middle of the part
            def lean(a):
                fp.SetOrientationDegrees(a); fp.SetPosition(pt(0, 0)); bb = yard(fp)
                return sum(ToMM(q.GetPosition().x) for q in fp.Pads() if q.GetNumber()) / len([q for q in fp.Pads() if q.GetNumber()]) - (bb[0] + bb[2]) / 2
            angle = max((0, 90, 180, 270), key=lean)
            put(fp, 0, 0, angle); bb = yard(fp)
            put(fp, x - (bb[0] + bb[2]) / 2 + (bb[2] - bb[0]) / 2 - (bb[2] - bb[0]) / 2, y - (bb[1] + bb[3]) / 2, angle)   # centred on y
            bb = yard(fp); fp.Move(pt(round(((X0 if "12 V" in p["value"] else X0 - 1.0) - bb[0]) / G) * G, 0))           # the USB sockets stand 1 mm proud of the edge
        else:
            put(fp, x, y)
        reserved.append(yard(fp))
    elif ref in circuit.SOCKETS:
        x, y, angle = circuit.SOCKETS[ref]
        fp.SetPosition(pt(x, y)); fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); fp.SetOrientationDegrees(angle)
        fp.Reference().SetLayer(pcbnew.B_Fab)

# blocks: one per schematic page, rows of parts in circuit.py's order; blocks fill columns from the north-west
groups, misfit = {}, []
for ref, (p, fp) in parts.items():
    if p["value"] not in FIXED and ref not in circuit.SOCKETS:
        groups.setdefault(p["group"], []).append(fp)
for group, fps in groups.items():
    sizes = []
    fps.sort(key=lambda fp: -round(yard(fp)[3] - yard(fp)[1]))     # tall parts first, so each row holds parts of one height; the listed order is kept within a height
    for fp in fps:
        put(fp, 0, 0); bb = yard(fp); e = 0.7 if fp.GetPadCount() > 6 else 0.0      # room for the fan-out of parts with many pins
        sizes.append((bb[2] - bb[0] + 2 * e, bb[3] - bb[1] + 2 * e, bb[0] - e, bb[1] - e))
    wide = max(max(s[0] for s in sizes) + GAP, (1.1 * sum((s[0] + GAP) * (s[1] + GAP) for s in sizes)) ** 0.5)
    rows, row, used = [], [], 0.0
    for i, s in enumerate(sizes):
        if row and used + s[0] + GAP > wide:
            rows.append(row); row, used = [], 0.0
        row.append(i); used += s[0] + GAP
    rows.append(row)
    w = max(sum(sizes[i][0] + GAP for i in r) for r in rows)
    h = sum(max(sizes[i][1] for i in r) + GAP for r in rows)
    spot = next(((x, y) for x in np.arange(AREA[0], AREA[2] - w, 0.5) for y in np.arange(AREA[1], AREA[3] - h, 0.5)      # first free place, west first
                 if not any(x < r[2] + CHANNEL and x + w + CHANNEL > r[0] and y < r[3] + CHANNEL and y + h + CHANNEL > r[1] for r in reserved)), None)
    if not spot:
        misfit.append("%s %.0f x %.0f" % (group[:30], w, h))
        continue
    col_x, y = float(spot[0]), float(spot[1])
    reserved.append((col_x, y, col_x + w, y + h))
    ry = y
    for r in rows:
        rx, tall = col_x, max(sizes[i][1] for i in r)
        for i in r:
            put(fps[i], rx - sizes[i][2], ry + (tall - sizes[i][1]) / 2 - sizes[i][3]); rx += sizes[i][0] + GAP
        ry += tall + GAP

assert not misfit, "the blocks do not fit; no room for: " + "; ".join(misfit)
for x, y in HOLES:
    fp = pcbnew.FootprintLoad(os.path.join(circuit.FOOTPRINTS, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
    fp.SetReference("H%d" % (HOLES.index((x, y)) + 1)); fp.SetPosition(pt(x, y)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    board.Add(fp)

# checks the rule check does not make
for ref, (x, y, angle) in circuit.SOCKETS.items():
    fp = parts[ref][1]
    assert fp.IsFlipped() and abs(ToMM(fp.GetPosition().x) - x) < 1e-6 and abs(ToMM(fp.GetPosition().y) - y) < 1e-6, ref + " is not on its header"
for ref, (p, fp) in parts.items():
    bb = yard(fp)
    assert ref in circuit.SOCKETS or not fp.IsFlipped(), ref + " is on the bottom face"
    assert ref in circuit.SOCKETS or bb[2] <= BODY[2], ref + " is on the tongue, over the chip board"
    assert p["value"] not in FIXED or "USB" not in p["value"] and "12 V" not in p["value"] or bb[0] <= X0 + 0.05, ref + " is not at the west edge"

# --- router ------------------------------------------------------------------------------------------------
W, H = int(round((X1 - X0) / G)) + 1, int(round((Y1 - Y0) / G)) + 1
R_N, R_W, R_WPAD = CLEAR + TRACK / 2 + SLACK, CLEAR + VIA / 2 + SLACK, 0.8      # vias and wide tracks stay 0.8 mm off the pads of parts with many pins: one track still fits between
nar = [np.zeros((H, W), np.int16) for _ in (0, 1)]        # 0 free, n: only net n may put a thin track here, -1 nobody
wid = [np.zeros((H, W), np.int16) for _ in (0, 1)]        # the same for a via or a wide track
novia = np.zeros((H, W), bool)
lo = lambda v, o: int(np.ceil((v - o) / G - 1e-6))
hi = lambda v, o: int(np.floor((v - o) / G + 1e-6))


def box(x0, y0, x1, y1):
    return slice(max(0, lo(y0, Y0)), max(0, hi(y1, Y0) + 1)), slice(max(0, lo(x0, X0)), max(0, hi(x1, X0) + 1))


def mark(a, sl, n):
    v = a[sl]
    v[(v != 0) & (v != n)] = -1
    v[v == 0] = n


def copper(layer, x0, y0, x1, y1, n, wide=R_W):
    mark(nar[layer], box(x0 - R_N, y0 - R_N, x1 + R_N, y1 + R_N), n)
    mark(wid[layer], box(x0 - wide, y0 - wide, x1 + wide, y1 + wide), n)


inside = np.zeros((H + 2, W + 2), bool)
for x0, y0, x1, y1 in (BODY, TONGUE):
    inside[1:-1, 1:-1][box(x0, y0, x1, y1)] = True
for x0, y0, x1, y1 in (WINDOW, CABLE):
    inside[1:-1, 1:-1][box(x0 + 0.01, y0 + 0.01, x1 + (1 if x1 >= X1 else -0.01), y1 - 0.01)] = False
for maps, cells in ((nar, 5), (wid, 6)):                  # edge clearance plus half the copper, in grid cells
    a = inside.copy()
    for _ in range(cells):
        a[1:-1] &= a[:-2] & a[2:]
        a[:, 1:-1] &= a[:, :-2] & a[:, 2:]
    for m in maps:
        m[~a[1:-1, 1:-1]] = -1
for x, y in HOLES:                                        # room for a screw head and a spacer
    for m in nar + wid:
        m[box(x - 3.3, y - 3.3, x + 3.3, y + 3.3)] = -1

ids = {name: i + 1 for i, name in enumerate(sorted(nets))}
pads = {}                                                 # net id -> [(layers, x0, y0, x1, y1)]
fine = []                                                 # (net id, layer, cell, step): narrow pads of parts with many pins, and the way out
for fp in board.GetFootprints():
    centre = fp.GetBoundingBox(False).GetCenter()
    for q in fp.Pads():
        if not (q.IsOnLayer(F) or q.IsOnLayer(B)):
            continue                                      # paste-only apertures
        bb = q.GetBoundingBox()
        r = (ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom()))
        n = ids.get(q.GetNetname(), -1)
        layers = (0, 1) if q.HasHole() else (1,) if fp.IsFlipped() else (0,)
        for l in layers:
            copper(l, *r, n, R_WPAD if fp.GetPadCount() > 6 else R_W + 0.05)
        novia[box(r[0] - 0.3, r[1] - 0.3, r[2] + 0.3, r[3] + 0.3) if q.HasHole() else box(*r)] = True
        if n > 0:
            pads.setdefault(n, []).append((layers, r))
            w, h = r[2] - r[0], r[3] - r[1]
            if fp.GetPadCount() > 6 and min(w, h) <= 0.45 and max(w, h) > 1.5 * min(w, h) and not q.HasHole():
                along_x = w > h
                out = (1 if q.GetPosition().x > centre.x else -1) if along_x else (1 if q.GetPosition().y > centre.y else -1)
                fine.append((n, layers[0], hi((r[1] + r[3]) / 2 + 0.049, Y0) * W + hi((r[0] + r[2]) / 2 + 0.049, X0), out * (1 if along_x else W), (w if along_x else h) / 2))

MOVES = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]
VIA_COST, LIMIT = 120, 700000
tracks, vias, failed = [], [], []


def nodes(r, layers, ok):
    d = 0.25 * min(r[2] - r[0], r[3] - r[1])               # pads have round corners: stay off the corners of the box
    ys, xs = box(r[0] + d, r[1] + d, r[2] - d, r[3] - d)
    found = [(y * W + x, l) for l in layers for y in range(ys.start, ys.stop) for x in range(xs.start, xs.stop) if ok[l][y * W + x]]
    return found


def search(starts, goal, ok, viaok, thru, aims, limit=LIMIT):
    """Cheapest path from any start to any cell where goal[layer][cell] is set. Cells are y * W + x."""
    def far(i):
        x, y = i % W, i // W
        return min(13 * max(abs(x - ax), abs(y - ay)) + 5 * min(abs(x - ax), abs(y - ay)) for ax, ay in aims) if aims else 0     # 1.3 x the distance: faster, paths up to 30 % longer
    best, back, heap = {}, {}, []
    for i, l in starts:
        best[(i, l)] = 0
        heapq.heappush(heap, (far(i), 0, i, l))
    while heap and len(best) < limit:
        f, ng, i, l = heapq.heappop(heap)
        g = -ng
        if g > best[(i, l)]:
            continue
        if goal[l][i]:
            path = [(i, l)]
            while path[-1] in back:
                path.append(back[path[-1]])
            return path, None
        okl = ok[l]
        steps = [(i + dy * W + dx, l, c) for dx, dy, c in MOVES if okl[i + dy * W + dx]]
        if (viaok[i] or thru[i]) and ok[1 - l][i]:
            steps.append((i, 1 - l, 0 if thru[i] else VIA_COST))
        for j, m, c in steps:
            if g + c < best.get((j, m), 1 << 60):
                best[(j, m)] = g + c
                back[(j, m)] = (i, l)
                heapq.heappush(heap, (g + c + far(j), -(g + c), j, m))     # among equals the deepest first
    if best and not heap:
        xs, ys = [i % W for i, _ in best], [i // W for i, _ in best]
        return None, "walled in: %d cells reached, x %.1f to %.1f, y %.1f to %.1f" % (len(best), X0 + min(xs) * G, X0 + max(xs) * G, Y0 + min(ys) * G, Y0 + max(ys) * G)
    return None, "search limit" if heap else "no start cell"


def lay(path, n, fat, thru):
    """Turn a path into tracks and vias, and close the cells around them to other nets."""
    xy = lambda i: (X0 + (i % W) * G, Y0 + (i // W) * G)
    width = lambda i, l: FAT if fat is not None and fat[l][i] else TRACK
    run = [path[0]]
    for a, b in zip(path, path[1:]):
        if a[1] != b[1]:
            if not thru[a[0]]:
                x, y = xy(a[0]); vias.append((x, y, n))
                for l in (0, 1):
                    copper(l, x - VIA / 2, y - VIA / 2, x + VIA / 2, y + VIA / 2, n)
                novia[box(x - 0.55, y - 0.55, x + 0.55, y + 0.55)] = True
            run = [b]
            continue
        w = min(width(*a), width(*b))
        straight = len(run) > 1 and b[0] - a[0] == a[0] - run[-2][0] and tracks[-1][5] == w
        if straight:
            tracks[-1] = tracks[-1][:2] + xy(b[0]) + tracks[-1][4:]
        else:
            tracks.append(xy(a[0]) + xy(b[0]) + (a[1], w, n))
        run.append(b)
    for i, l in path:
        x, y = xy(i); h = width(i, l) / 2
        copper(l, x - h, y - h, x + h, y + h, n)


def usable(n, layer_maps):
    return [((m == 0) | (m == n)) for m in layer_maps]


def route(name, plane=False, fat=False):
    n = ids[kicad_name.get(name, name)]
    mine = sorted(pads.get(n, []), key=lambda p: (p[1][0], p[1][1]))
    if len(mine) < 2 and not plane:
        return
    thru_np = np.zeros((H, W), bool)
    near = np.zeros((H, W), bool)
    for layers, r in mine:
        if len(layers) == 2:
            thru_np[box(*r)] = True
        near[box(r[0] - 4.0, r[1] - 4.0, r[2] + 4.0, r[3] + 4.0)] = True
    thru = thru_np.tobytes()
    centre = lambda r: (hi((r[0] + r[2]) / 2, X0), hi((r[1] + r[3]) / 2, Y0))
    done, todo = ([], list(mine)) if plane else ([mine[0]], mine[1:])
    goal = [bytearray(W * H), bytearray(W * H)]
    while todo:
        thin, broad = usable(n, nar), usable(n, wid)
        ok_np = [b | (t & near) for t, b in zip(thin, broad)] if fat else thin
        ok = [a.tobytes() for a in ok_np]
        viaok = (broad[0] & broad[1] & ~novia).tobytes()
        fatmap = [b.tobytes() for b in broad] if fat else None
        if plane:                                         # a short stub to the nearest place for a via; pads with a hole are on the plane already
            layers, r = todo.pop(0)
            if len(layers) == 2:
                continue
            g0 = bytearray(viaok)
            for x, y, m in vias:
                if m == n:
                    g0[hi(y, Y0) * W + hi(x, X0)] = 1
            path, why = search(nodes(r, layers, ok), [g0, bytes(W * H)], ok, bytes(W * H), thru, None, 60000)
            if path:
                end = path[0][0]
                lay(path[::-1], n, None, thru)
                x, y = X0 + (end % W) * G, Y0 + (end // W) * G
                if (x, y, n) not in vias:
                    vias.append((x, y, n))
                    for l in (0, 1):
                        copper(l, x - VIA / 2, y - VIA / 2, x + VIA / 2, y + VIA / 2, n)
                    novia[box(x - 0.55, y - 0.55, x + 0.55, y + 0.55)] = True
            else:
                failed.append((name, r, why))
            continue
        if not any(goal[0]) and not any(goal[1]):
            for i, l in nodes(done[0][1], done[0][0], ok):
                goal[l][i] = 1
        aims = [centre(p[1]) for p in done]
        k = min(range(len(todo)), key=lambda k: min(abs(centre(todo[k][1])[0] - ax) + abs(centre(todo[k][1])[1] - ay) for ax, ay in aims))
        layers, r = todo.pop(k)
        cx, cy = centre(r)
        aims = sorted(aims, key=lambda a: abs(a[0] - cx) + abs(a[1] - cy))[:6]
        path, why = search(nodes(r, layers, ok), goal, ok, viaok, thru, aims)
        if path:
            lay(path, n, fatmap, thru)
            for i, l in path + nodes(r, layers, ok):
                goal[l][i] = 1
            done.append((layers, r))
        else:
            failed.append((name, r, why))


started = time.time()
for n, layer, cell, step, half in fine:                  # fan-out: a straight track 0.9 mm beyond each narrow pad, before anything can fence it in
    run = [(cell + k * step, layer) for k in range(int(round((half + 0.9) / G)) + 1)]
    if all(nar[layer].flat[i] in (0, n) for i, _ in run):
        lay(run, n, None, bytes(W * H))
if os.environ.get("ROUTE_LOOK"):                              # print the thin-track map around a point: x,y
    lx, ly = (float(v) for v in os.environ["ROUTE_LOOK"].split(","))
    cx, cy = hi(lx, X0), hi(ly, Y0)
    for yy in range(cy - 9, cy + 10):
        print(" ".join("%4d" % nar[0][yy, xx] for xx in range(cx - 9, cx + 10)))
span = lambda name: max(max(r[2] for _, r in pads[ids[name]]) - min(r[0] for _, r in pads[ids[name]]), max(r[3] for _, r in pads[ids[name]]) - min(r[1] for _, r in pads[ids[name]]))
fat_names = [kicad_name[n] for n in FAT_NETS]
plane_names = [kicad_name[n] for n in PLANES]
signal = sorted((n for n in ids if n not in fat_names and n not in plane_names and len(pads.get(ids[n], [])) > 1), key=span)
only = os.environ.get("ROUTE_ONLY", "").split(",") if os.environ.get("ROUTE_ONLY") else None      # for a quick look at a few nets
for name in plane_names:
    route(name, plane=True)
print("planes: %d vias, %d pads without one, %.0f s" % (len(vias), len(failed), time.time() - started), flush=True)
fine_nets = {n for n, _, _, _, _ in fine}
local = [name for name in signal if ids[name] in fine_nets and span(name) < 12.0]      # short nets at the many-pin parts go first: nothing can fence their pins in yet
for name in local:
    if not only or any(o in name for o in only):
        route(name)
print("nets at many-pin parts: %d, %d open, %.0f s" % (len(local), len(failed), time.time() - started), flush=True)
for name in fat_names:
    if not only or any(o in name for o in only):
        route(name, fat=True)
print("supply nets: %d open, %.0f s" % (len(failed), time.time() - started), flush=True)
for k, name in enumerate(signal):
    if name not in local and (not only or any(o in name for o in only)):
        route(name)
print("signals: %d nets, %d connections open, %.0f s" % (len(signal), len(failed), time.time() - started), flush=True)

for x0, y0, x1, y1, layer, w, n in tracks:
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pt(x0, y0)); t.SetEnd(pt(x1, y1)); t.SetLayer((F, B)[layer]); t.SetWidth(mm(w)); t.SetNetCode(nets[next(k for k, v in ids.items() if v == n)].GetNetCode())
    board.Add(t)
name_of = {v: k for k, v in ids.items()}
for x, y, n in vias:
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(x, y)); v.SetWidth(F, mm(VIA)); v.SetDrill(mm(DRILL)); v.SetNet(nets[name_of[n]]); v.SetLayerPair(F, B)
    board.Add(v)
for name, layer in PLANES.items():
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(nets[kicad_name[name]]); z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    poly = z.Outline(); poly.NewOutline()
    for x, y in ((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)):
        poly.Append(pt(x, y))
    board.Add(z)

text("photoDemo01 controller rev A", (75.5, 59.0), 1.1)
for label, (x, y) in LABELS:
    text(label, (x, y), 0.9)
DX = 34.0                                                 # everything above is in the chip board's coordinates; this puts the board on the drawing sheet
for item in list(board.GetFootprints()) + list(board.GetTracks()) + list(board.GetDrawings()) + list(board.Zones()):
    item.Move(pt(DX, 0))
ds = board.GetDesignSettings()
ds.SetAuxOrigin(pt(X0 + DX, Y1))
ds.m_MinClearance, ds.m_TrackMinWidth, ds.m_CopperEdgeClearance = mm(CLEAR), mm(TRACK), mm(EDGE)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
title = board.GetTitleBlock()
title.SetTitle("photoDemo01 controller board"); title.SetRevision("A"); title.SetDate("2026-12-10")
title.SetComment(0, "Generated by controller/make_board.py from controller/circuit.py. Never built.")
pcbnew.SaveBoard(OUT, board)
rules = {"min_clearance": CLEAR, "min_track_width": TRACK, "min_copper_edge_clearance": EDGE, "min_via_diameter": 0.4,
         "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.1, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25}
pro = os.path.join(HERE, "controller.kicad_pro")
project = json.load(open(pro)) if os.path.exists(pro) else {}
project.setdefault("meta", {"filename": "controller.kicad_pro", "version": 3})
project["board"] = {"design_settings": {"rules": rules, "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore"}}}
project["net_settings"] = {"classes": [{"name": "Default", "clearance": CLEAR, "track_width": TRACK, "via_diameter": VIA, "via_drill": DRILL}]}
json.dump(project, open(pro, "w"), indent=1)
with open(os.path.join(HERE, "unrouted.txt"), "w") as f:
    f.writelines("%s at %.2f, %.2f: %s\n" % (name, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, why) for name, r, why in failed)
print("%s: %s - %d parts, %d tracks, %d vias, %d connections not routed (unrouted.txt), %.0f s"
      % ("OK" if not failed else "INCOMPLETE", OUT, len(parts), len(tracks), len(vias), len(failed), time.time() - started))
