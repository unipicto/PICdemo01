"""Waveguide modes, bend loss and facet mode size for the chip's two waveguide types (femwell, finite elements).

    python waveguide_sim.py  ->  results/waveguides.png, results/waveguides.txt

The demo PDK draws waveguides but publishes no cross-section, so the stack below is a generic InP one,
assumed: InP substrate, 0.5 um Q(1.25) core, 1.5 um InP top cladding, air above. Shallow guides are etched
to 0.1 um into the core, deep guides to 1 um below it; widths and minimum radii are the PDK's
(nazca demofab: xsShallow 3.0 um / 200 um, xsDeep 1.5 um / 75 um). The facet coupler (demo.io) is a
straight 3.0 um shallow guide, so the shallow mode is what the lens array sees: connector_sim.py
assumes a round 1.5 um mode-field radius there (W_CHIP), checked here.

Bends: femwell's conformal map, with an absorbing border so light that leaves the guide is lost (the
imaginary part of the mode index gives the loss). The same border shows whether the first-order mode
is guided (low loss) or leaks away (single-mode guide).
"""
import os
from collections import OrderedDict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from femwell.maxwell.waveguide import compute_modes
from femwell.mesh import mesh_from_OrderedDict
from shapely.geometry import box
from skfem import Basis, ElementTriP0, Functional
from skfem.io.meshio import from_meshio

from connector_sim import W_CHIP

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
WL = 1.55
N = {"InP": 3.1695, "Q": 3.36, "air": 1.0}            # 1550 nm; Q(1.25) quaternary, generic value
CORE, CLAD, SHALLOW_STOP, DEEP_BELOW = 0.5, 1.5, 0.1, 1.0
GUIDES = {"shallow": (3.0, 200.0), "deep": (1.5, 75.0)}   # width, PDK minimum radius (um)
HALF, SUB, AIR, BORDER = 6.0, 4.5, 2.5, 1.8           # window half-width, depth, air above; absorber width
RADII = {"shallow": [100, 150, 200, 300, 500], "deep": [30, 50, 75, 100, 150]}


def structure(kind):
    w, top = GUIDES[kind][0], CORE + CLAD
    if kind == "shallow":
        shapes = OrderedDict(ridge_core=box(-w / 2, CORE - SHALLOW_STOP, w / 2, CORE), ridge_clad=box(-w / 2, CORE, w / 2, top),
                             slab=box(-HALF, 0, HALF, CORE - SHALLOW_STOP), substrate=box(-HALF, -SUB, HALF, 0))
        index = {"ridge_core": "Q", "ridge_clad": "InP", "slab": "Q", "substrate": "InP"}
    else:
        shapes = OrderedDict(core=box(-w / 2, 0, w / 2, CORE), clad=box(-w / 2, CORE, w / 2, top),
                             pedestal=box(-w / 2, -DEEP_BELOW, w / 2, 0), substrate=box(-HALF, -SUB, HALF, -DEEP_BELOW))
        index = {"core": "Q", "clad": "InP", "pedestal": "InP", "substrate": "InP"}
    shapes["air"] = box(-HALF, -SUB, HALF, top + AIR)
    index["air"] = "air"
    fine = {k: {"resolution": 0.12 if k == "slab" else 0.07, "distance": 1.0} for k in shapes if k not in ("substrate", "air")}
    mesh = from_meshio(mesh_from_OrderedDict(shapes, fine, default_resolution_max=0.5))   # second-order elements
    basis0 = Basis(mesh, ElementTriP0())
    eps = basis0.zeros(dtype=complex)
    for name, mat in index.items():
        eps[basis0.get_dofs(elements=name)] = N[mat] ** 2
    x, y = basis0.doflocs
    depth = np.maximum.reduce([x - (HALF - BORDER), -(HALF - BORDER) - x, -(SUB - BORDER) - y, np.zeros_like(x)]) / BORDER
    eps += 1j * 0.6 * depth ** 2                         # graded absorber on the sides and the bottom
    return basis0, eps


FLOOR = 1e-3                                           # dB per turn: below this the absorber's own loss dominates


def loss(db):
    return "< %.3f dB (solver floor)" % FLOOR if db < FLOOR else "%.3f dB" % db


def db_per_cm(neff):
    return 10 * np.log10(np.e) * 4 * np.pi * neff.imag / WL * 1e4


def mode_size(mode):
    """1/e^2 intensity radii (second moments) and the centre, um."""
    intensity, basis = mode.calculate_intensity()
    if not isinstance(basis, Basis):
        intensity, basis = basis, intensity
    w = basis.interpolate(intensity)
    total = Functional(lambda v: v.i).assemble(basis, i=w)
    cx = Functional(lambda v: v.i * v.x[0]).assemble(basis, i=w) / total
    cy = Functional(lambda v: v.i * v.x[1]).assemble(basis, i=w) / total
    sx = Functional(lambda v: v.i * (v.x[0] - cx) ** 2).assemble(basis, i=w) / total
    sy = Functional(lambda v: v.i * (v.x[1] - cy) ** 2).assemble(basis, i=w) / total
    return 2 * np.sqrt(sx), 2 * np.sqrt(sy), (cx, cy), basis, intensity


def gauss_coupling(basis, intensity, centre, w0):
    """Power coupling of the mode (field ~ sqrt(intensity), flat phase) to a round Gaussian of waist w0."""
    i = basis.interpolate(np.clip(intensity, 0, None))
    g = lambda v: np.exp(-((v.x[0] - centre[0]) ** 2 + (v.x[1] - centre[1]) ** 2) / w0 ** 2)
    num = Functional(lambda v: np.sqrt(v.i) * g(v)).assemble(basis, i=i) ** 2
    return num / (Functional(lambda v: v.i).assemble(basis, i=i) * np.pi * w0 ** 2 / 2)


def main():
    lines = ["# Waveguides (waveguide_sim.py)", "", "Generic InP stack, assumed (see the file header). 1550 nm, TE-like modes.", "",
             "| Guide | Width | n_eff TE0 | First-order mode | Mode radius x, y (1/e^2) |", "|---|---|---|---|---|"]
    res = {}
    for kind, (w, rmin) in GUIDES.items():
        basis0, eps = structure(kind)
        print(kind, basis0.mesh.t.shape[1], "triangles", flush=True)
        modes = compute_modes(basis0, eps, wavelength=WL, num_modes=4, order=2)
        te = sorted([m for m in modes if m.te_fraction > 0.7], key=lambda m: -m.n_eff.real)
        wx, wy, centre, ibasis, inten = mode_size(te[0])
        first = te[1] if len(te) > 1 else None
        guided1 = first is not None and db_per_cm(first.n_eff) < 10
        lines.append("| %s | %.1f um | %.4f | %s | %.2f um, %.2f um |" % (
            kind, w, te[0].n_eff.real,
            "guided, %.3f (multimode)" % first.n_eff.real if guided1 else "leaks away (single-mode)" if first else "none found (single-mode)", wx, wy))
        bend = []
        for r in RADII[kind]:
            m = compute_modes(basis0, eps, wavelength=WL, num_modes=1, order=2, radius=r, n_guess=te[0].n_eff.real)[0]
            bend.append(db_per_cm(m.n_eff) * 1e-4 * np.pi * r / 2)      # dB per 90 degree turn
        res[kind] = dict(mode=te[0], wx=wx, wy=wy, centre=centre, ibasis=ibasis, inten=inten, bend=bend, rmin=rmin, basis0=basis0)
    lines += ["", "| Guide | Radius | Bend loss per 90 deg |", "|---|---|---|"]
    for kind, r in res.items():
        lines += ["| %s | %d um%s | %s |" % (kind, rad, " (PDK minimum)" if rad == r["rmin"] else "", loss(b)) for rad, b in zip(RADII[kind], r["bend"])]
    s = res["shallow"]
    waists = np.linspace(0.6, 3.0, 49)
    eta = np.array([gauss_coupling(s["ibasis"], s["inten"], s["centre"], w0) for w0 in waists])
    at_assumed = gauss_coupling(s["ibasis"], s["inten"], s["centre"], W_CHIP)
    best = waists[eta.argmax()]
    lines += ["", "## Facet: the shallow mode against a round Gaussian spot", "",
              "- connector_sim.py assumes a %.1f um mode-field radius: coupling %.1f %% (%.2f dB)." % (W_CHIP, 100 * at_assumed, -10 * np.log10(at_assumed)),
              "- Best round spot %.2f um: %.1f %% (%.2f dB); the mode is %.2f x %.2f um, so a round spot cannot match it fully." % (
                  best, 100 * eta.max(), -10 * np.log10(eta.max()), s["wx"], s["wy"]),
              "- Bend loss at the PDK minimum radius: shallow %s, deep %s per 90 deg." % (
                  loss(s["bend"][RADII["shallow"].index(200)]), loss(res["deep"]["bend"][RADII["deep"].index(75)])), ""]
    with open(os.path.join(OUT, "waveguides.txt"), "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    plot(res, waists, eta)


def plot(res, waists, eta):
    fig, axs = plt.subplots(2, 2, figsize=(12, 8.5))
    for ax, kind in zip(axs[0], res):
        r = res[kind]
        m = r["ibasis"].mesh
        p = m.p[:, m.t]
        ax.tripcolor(p[0].T.ravel(), p[1].T.ravel(), np.arange(3 * m.t.shape[1]).reshape(-1, 3), r["inten"].reshape(-1, 3).ravel()
                     if r["inten"].size == 3 * m.t.shape[1] else r["inten"], shading="gouraud", cmap="magma")
        w, top = GUIDES[kind][0], CORE + CLAD
        outline = ([(-w / 2, CORE - SHALLOW_STOP), (-w / 2, top), (w / 2, top), (w / 2, CORE - SHALLOW_STOP)] if kind == "shallow"
                   else [(-w / 2, -DEEP_BELOW), (-w / 2, top), (w / 2, top), (w / 2, -DEEP_BELOW)])
        ax.plot(*zip(*outline), color="c", lw=0.8)
        ax.axhline(0, color="c", lw=0.5, ls=":"); ax.axhline(CORE, color="c", lw=0.5, ls=":")
        ax.set_xlim(-4, 4); ax.set_ylim(-2.5, 3); ax.set_aspect("equal")
        ax.set_title("%s guide, %.1f um: TE0 intensity, n_eff %.4f\nradius %.2f x %.2f um (1/e^2); dotted: core" % (
            kind, w, r["mode"].n_eff.real, r["wx"], r["wy"]), fontsize=10)
        ax.set_xlabel("um")
    ax = axs[1, 0]
    for kind, c in (("shallow", "tab:blue"), ("deep", "tab:red")):
        ax.semilogy(RADII[kind], np.maximum(res[kind]["bend"], 1e-5), "o-", color=c, label=kind)
        ax.axvline(res[kind]["rmin"], color=c, ls="--", lw=0.8)
    ax.axhspan(1e-6, FLOOR, color="0.85", zorder=0); ax.text(32, 2e-5, "solver floor", fontsize=8, color="0.4")
    ax.set_xscale("log"); ax.set_ylim(1e-5, 2); ticks = sorted(set(RADII["shallow"] + RADII["deep"]))
    ax.set_xticks(ticks, [str(t) for t in ticks]); ax.minorticks_off(); ax.set_xlabel("bend radius, um (dashed: PDK minimum)"); ax.set_ylabel("dB per 90 deg turn")
    ax.grid(True, which="both", alpha=0.3); ax.legend(); ax.set_title("Bend loss (absorbing border)", fontsize=10)
    ax = axs[1, 1]
    ax.plot(waists, -10 * np.log10(eta), color="k")
    ax.axvline(W_CHIP, color="tab:orange", ls="--", label="connector_sim.py assumption")
    ax.set_xlabel("round spot radius at the facet, um (1/e^2 intensity)"); ax.set_ylabel("mode mismatch, dB")
    ax.grid(alpha=0.3); ax.legend(); ax.set_title("Facet: shallow mode into a round Gaussian spot", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "waveguides.png"), dpi=130)


if __name__ == "__main__":
    main()
