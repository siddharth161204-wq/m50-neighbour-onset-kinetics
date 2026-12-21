"""Stage 19 (Brief 40), Part A0 item 8: the three-dimensional neighbour at the module's gap, for a registered handful
of checks of the cross-section (DECISIONS D237 (8)).

`Cell3Gap` is the archive's resolved neighbour (`v12_model.Cell2Contact`, the base mesh, Stage 5's form) with its
boundary vectors set by the rules the cross-section follows at the gap (D235, D236), and nothing else changed:
  - the link to the trigger over the 45 degree sector: the air of the gap, k_air / (g + 2R (1 - cos theta)),
    assembled on the sector's facets and scaled to the exact integral (as the archive scales its contact);
  - the radiation received from the trigger: eps^2 sigma F A_lat at the module's pitch, shared by f_local;
  - room convection over the ends and over the lateral facets beyond 105 degrees, room radiation over the whole
    outer surface, at the configuration's coefficient and emissivity;
  - the FR4 case that conducts: the two end sheets as conductances from the trigger to the cap's and the base's
    discs (the archive's tab path, g_pos = g_neg = one sheet's conductance), where the cross-section spreads it.
The ring's radiation is not represented here; the checks set the three-dimensional cell beside the cross-section
with the ring off in both. The thermocouple's probes are Stage 10's three nodes (D102 (4)).
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage10_inputs as IN10              # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402

LP = V.LP
PROBES = {"facing": IN10.NODES["facing"]["node"], "right": IN10.NODES["side"]["node"],
          "away": IN10.NODES["away"]["node"]}


class Cell3Gap(V.Cell2Contact):
    def __init__(self, gap=G.GAP_M, h_conv=None, eps=None, conv_from_deg=105.0, refine=1.0, k_radial=None,
                 k_axial=None, intorder=6):
        from skfem import FacetBasis, ElementTetP1, LinearForm, asm
        super().__init__(2000.0, refine, k_radial, k_axial, intorder, "stage5")
        h = LP.H_CONV if h_conv is None else float(h_conv)
        eps = LP.EPS if eps is None else float(eps)
        self.gap, self.eps, self.h_conv_coef = float(gap), eps, h
        s = G.pitch(gap)
        self.s, self.F = s, G.f_pair(s)
        m = self.mesh
        e = ElementTetP1()
        gp = self.gap

        @LinearForm
        def air(v, w):
            th = np.abs(np.arctan2(w.x[1], w.x[0]))
            return LP.K_AIR / (gp + 2.0 * G.R * (1.0 - np.cos(th))) * v

        @LinearForm
        def view(v, w):
            th = np.arctan2(w.x[1], w.x[0])
            return G.f_local(np.abs(th), s) * v

        cf = math.radians(conv_from_deg)

        @LinearForm
        def conv(v, w):
            th = np.abs(np.arctan2(w.x[1], w.x[0]))
            end = (w.x[2] < 1e-9) | (w.x[2] > G.LZ - 1e-9)
            return np.where(end | (th > cf), 1.0, 0.0) * v

        w_air = asm(air, FacetBasis(m, e, facets=self.groups["sector"], intorder=intorder))
        G_air = G.LZ * 2.0 * G.air_integral(0.0, G.SECTOR, gp)
        self.d_gap_unit = G_air * w_air / (2 * w_air.sum())
        g_view = asm(view, FacetBasis(m, e, facets=self.groups["lateral"], intorder=intorder))
        self.g_rad = eps ** 2 * LP.SIGMA * self.F * LP.A_LAT * g_view / (2 * g_view.sum())
        w_conv = asm(conv, FacetBasis(m, e, facets=self.groups["outer"], intorder=intorder))
        full = lambda k: 2 * self.w[k].sum()
        a_conv_exact = (LP.A_CELL - LP.A_LAT) + (math.pi - cf) / math.pi * LP.A_LAT
        self.d_conv_unit = h * a_conv_exact * w_conv / (2 * w_conv.sum())
        self.w_rad = eps * LP.SIGMA * LP.A_CELL * self.w["outer"] / full("outer")
        self.geom.update({"G_air_exact": G_air, "G_air_mesh": 2 * float(self.d_gap_unit.sum()),
                          "A_conv_mesh": 2 * float(w_conv.sum()), "A_conv_exact": a_conv_exact,
                          "F_pair": self.F})
        self.probes = dict(PROBES)
