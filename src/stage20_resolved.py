"""Stage 20 (Brief 46), Part A0 item 9: the three-dimensional neighbour at the module's gap with a smaller footprint.

`stage19_resolved.Cell3Gap` unchanged, with the delivery's node weights for the four footprints of D254: "half" (the
archive's own weights), "sixth" (|theta| <= 30 degrees over the whole height), "half_low" (the facing half over the
lower half of the height, z <= L/2) and "sixth_low". A new footprint's weights are integrated exactly over each
lateral facet clipped by the region's planes, Stage 13's rule (`stage13_inputs._clip`). The clocks: C4 and C1 from the
hottest node, C8 from the mean, as `stage15_model.run_resolved15` reads them. In this model the can is not a node of
its own (its capacity and conductance sit on the roll's outer nodes, D10), so C4 in the roll is not read here. The
ring's radiation is not represented (D237 (8))."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage13_inputs as IN13              # noqa: E402  (unchanged)
import stage8_model as M8                  # noqa: E402  (unchanged)
import stage15_model as M15                # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402  (unchanged)
import stage19_resolved as R3              # noqa: E402  (unchanged)
import stage20_section as S20              # noqa: E402

K0 = 273.15
SIXTH = (np.array([math.sin(math.pi / 6), -math.cos(math.pi / 6), 0.0]), 0.0)      # y <= x tan 30 degrees
FACING = (np.array([1.0, 0.0, 0.0]), 0.0)                                         # x >= 0
LOWER = (np.array([0.0, 0.0, -1.0]), -0.5 * G.LZ)                                  # z <= L/2
PLANES = {"half": [FACING], "sixth": [SIXTH], "half_low": [FACING, LOWER], "sixth_low": [SIXTH, LOWER]}
AREA = {"half": S20.footprint_area(math.pi / 2), "sixth": S20.footprint_area(math.pi / 6),
        "half_low": S20.footprint_area(math.pi / 2, 0.5), "sixth_low": S20.footprint_area(math.pi / 6, 0.5)}


def clipped_weights(model, planes):
    """Node weights of a uniform flux over the lateral facets' parts inside every plane n . x >= c (half model)."""
    m = model.mesh
    w = np.zeros(m.p.shape[1])
    for f in model.groups["lateral"]:
        nodes = m.facets[:, f]
        P = m.p[:, nodes].T
        poly = P.copy()
        for n_, c_ in planes:
            if len(poly) == 0:
                break
            poly = IN13._clip(poly, n_, c_)
        if len(poly) < 3:
            continue
        e1, e2 = P[1] - P[0], P[2] - P[0]
        M = np.array([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]])
        for i in range(1, len(poly) - 1):
            tri = np.array([poly[0], poly[i], poly[i + 1]])
            area = 0.5 * np.linalg.norm(np.cross(tri[1] - tri[0], tri[2] - tri[0]))
            g = tri.mean(axis=0) - P[0]
            l1, l2 = np.linalg.solve(M, np.array([g @ e1, g @ e2]))
            w[nodes] += area * np.array([1.0 - l1 - l2, l1, l2])
    return w


def share(model, footprint):
    """W to each node of the half model per W of the whole cell."""
    if footprint == "half":
        w, _ = M8.surface_weights(model, "half")
    else:
        w = clipped_weights(model, PLANES[footprint])
    return w / (2.0 * w.sum())


def weights_check(model):
    """The clipped weights' areas (whole cell) against the exact ones, and "half" clipped against the archive's."""
    out = {}
    for name, planes in PLANES.items():
        a = 2.0 * float(clipped_weights(model, planes).sum())
        out[name] = {"A_mesh_m2": a, "A_exact_m2": AREA[name], "rel": a / AREA[name] - 1.0}
    w, _ = M8.surface_weights(model, "half")
    a, b = w / w.sum(), clipped_weights(model, PLANES["half"])
    out["half"]["largest_share_difference"] = float(np.abs(a - b / b.sum()).max() / a.max())
    return out


def run(model, f1, pulse, footprint, kin, Ta, t_end=900.0, stop="C8", probes=True):
    """One run. pulse: a stage7_model.Event or None. stop: "C8", "C1", "C4" (the hottest node) or None."""
    src = [M8.Source("ejecta", pulse, share(model, footprint))] if pulse is not None else []
    q = M15.run_resolved15(model, f1, 0.0, 0.0, kin=kin, t_amb=Ta, t_end=t_end,
                           stop_level={"C1": S20.T_LEVEL, "C4": S20.T_C4}.get(stop),
                           levels={"C4": S20.T_C4, "C1": S20.T_LEVEL}, probes=(dict(model.probes) if probes else None),
                           keep_series=False, max_facts=6, sources=src, max_sub=(4096 if src else None), sei0=None,
                           stop_mean=(S20.T_LEVEL if stop == "C8" else None), shift_K=0.0, accounts_dt=None)
    return q
