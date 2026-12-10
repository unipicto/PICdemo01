"""Field-solver check of the RF feed: 2D quasi-static cross-sections.

Solves Laplace's equation on each cross-section of the coplanar feed (finite
differences on a graded grid, half the structure, magnetic wall on the centre
line) once with the InP substrate and once in air; the two capacitances give
Z0 = 377 / sqrt(C * C_air) and the effective index. Unlike the closed formula in
inp_blocks.py it can take a substrate of finite thickness, a metal carrier under
the chip and metal of finite thickness.

Run: .venv\\Scripts\\python.exe cpw_fieldsolve.py     (imports inp_blocks, which rebuilds the GDS)

shortcut: cross-sections only, no losses, no dispersion, nothing along the line
(taper, bends, the open ground ends); use a 3D full-wave solver for those.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

EPS = 12.4          # InP, as inp_blocks.EPS_INP
FAR = 3000.0        # distance to the outer (open) walls, um


def graded(points, h0, ratio=1.15, hmax=150.0):
    """Grid nodes through all points, h0 fine next to each and growing away from it."""
    points, nodes = sorted(points), list(points)
    for p, q in zip(points, points[1:]):
        s, h = h0, h0
        while s < (q - p) / 2 - h / 2:
            nodes += [p + s, q - s]
            s, h = s + h, min(h * ratio, hmax)
    return np.unique(np.round(nodes, 9))


def impedance(width, gap, ground, substrate=None, carrier=False, metal=0.0, h0=0.05):
    """Z0 (ohm) and effective index. substrate=None: thick; carrier: metal under the chip."""
    a, b, c = width / 2, width / 2 + gap, width / 2 + gap + ground
    bottom = -(substrate or FAR)
    x = graded([0, a, b, c, c + FAR], h0)
    y = graded([bottom - (0 if carrier or not substrate else FAR), bottom, 0, metal, metal + FAR], h0)
    X, Y = np.meshgrid(x, y, indexing="ij")
    in_metal = (Y > -1e-9) & (Y < metal + 1e-9)
    signal, grounded = in_metal & (X < a + 1e-9), in_metal & (X > b - 1e-9) & (X < c + 1e-9)
    if carrier:
        grounded |= np.isclose(Y, bottom)
    fixed, v0 = (signal | grounded).ravel(), signal.ravel().astype(float)
    dx, dy = np.diff(x), np.diff(y)
    n = np.arange(x.size * y.size).reshape(x.size, y.size)
    caps = []
    for eps_sub in (EPS, 1.0):
        eps = np.where((y[:-1] + dy / 2 > bottom) & (y[:-1] + dy / 2 < 0), eps_sub, 1.0) * np.ones((dx.size, 1))
        ex, ey = eps * dy, eps * dx[:, None]              # each grid edge carries half of both cells beside it
        wh = (np.pad(ex, ((0, 0), (1, 0))) + np.pad(ex, ((0, 0), (0, 1)))) / 2 / dx[:, None]
        wv = (np.pad(ey, ((1, 0), (0, 0))) + np.pad(ey, ((0, 1), (0, 0)))) / 2 / dy
        p = np.concatenate([n[:-1].ravel(), n[:, :-1].ravel()])
        q = np.concatenate([n[1:].ravel(), n[:, 1:].ravel()])
        w = np.concatenate([wh.ravel(), wv.ravel()])
        A = coo_matrix((np.concatenate([w, w, -w, -w]), (np.concatenate([p, q, p, q]), np.concatenate([p, q, q, p])))).tocsr()
        v = v0.copy()
        v[~fixed] = spsolve(A[~fixed][:, ~fixed].tocsc(), -A[~fixed][:, fixed] @ v0[fixed])
        caps.append(2 * v @ (A @ v))                      # stored energy of both halves, in units of eps0
    return 376.730 / np.sqrt(caps[0] * caps[1]), np.sqrt(caps[0] / caps[1])


if __name__ == "__main__":
    import inp_blocks as chip

    assert EPS == chip.EPS_INP
    # Self-check: a thick substrate with thin metal is the case the closed formula solves exactly.
    for width, gap, ground in ((20, 12, 200), (80, 45, 80)):
        exact, (z, _) = chip.cpw_impedance(width, gap, ground), impedance(width, gap, ground)
        coarse = impedance(width, gap, ground, h0=0.1)[0]
        print("self-check %g/%g/%g um: formula %.2f, solver %.2f ohm (%.2f on a grid twice as coarse)" % (width, gap, ground, exact, z, coarse))
        assert abs(z / exact - 1) < 0.01, "solver and formula disagree on the case both should get right"

    t, w, g = chip.TAPER[len(chip.TAPER) // 2]
    sections = (("probe pads", chip.RF_PAD[0], chip.GAP_PAD, chip.GROUND_PAD),
                ("taper %d%%" % (100 * t), w, g, chip.X_PAD_GROUND - w / 2 - g),
                ("track", chip.W_RF, chip.GAP_TRACK, chip.X_GROUND - chip.W_RF / 2 - chip.GAP_TRACK),
                ("beside modulator pad", chip.DC_PAD, chip.GAP_BLOCK, chip.GROUND_WIDTH))
    SUB, METAL = chip.CHIP_THICKNESS, chip.METAL_THICKNESS    # the case the layout's gaps are solved for is the last column
    cases = (("thick substrate", {}), ("%g um chip in air" % SUB, {"substrate": SUB}),
             ("%g um chip on metal" % SUB, {"substrate": SUB, "carrier": True}),
             ("in air, %g um metal" % METAL, {"substrate": SUB, "metal": METAL}))
    print("\n%-22s %8s" % ("ohm (index)", "formula") + "".join("%22s" % name for name, _ in cases))
    for name, width, gap, ground in sections:
        row = "%-22s %8.1f" % (name, chip.cpw_impedance(width, gap, ground))
        for _, kw in cases:
            row += "%15.1f (%.2f)" % impedance(width, gap, ground, **kw)
        print(row)
