"""Stage 19 (Brief 40), Part A0 items 4 and 6: the seven-cell module's geometry and the paths across its 3 mm gap.

Read, Jones and Marco (2024), Section 2.1: seven LG INR21700-M50 cells "arranged in a hexagonal packing arrangement,
with a 3 mm gap between adjacent cells". The cells are the archive's M50 (radius R = 10.55 mm, length L = 70.1 mm,
`v12_model`), so the centre-to-centre distance is s = 2 R + g = 24.1 mm.

Frame. Everything is in the frame of the solved neighbour N, the cell whose cross-section is integrated: N's centre at
the origin, theta measured on N from the line towards the trigger, which sits at distance s in the direction theta = 0.
Around the trigger lie the six neighbours; two of them, N's ring neighbours, sit at distance s from N in the
directions theta = +60 and -60 degrees; the other three, further round the ring, at sqrt(3) s (theta = +-30 degrees
from the line through the trigger) and 2 s (theta = 0, behind the trigger).

The paths (A0 item 6, derived, none fitted):
  - radiation between N and the trigger with the view factor of two infinite parallel cylinders of equal radius
    (`f_pair`, the formula the two-cell study and D38 use, at X = s / 2R), distributed over N's surface by its local
    value (`f_local`, the two-cell study's `f_local` with the centre distance as an argument), and checked against a
    numerical integration of the two-dimensional kernel (`check_view`);
  - the radiation N receives from the other six cells' cans (the ring rule, `ring_kernel`): every neighbour's
    temperature field is N's by the module's sixfold symmetry, so the kernel maps each of their surface points onto
    N's own face at the same angle from its trigger line; computed by numerical integration with the lines of sight
    that other cylinders block removed;
  - conduction through the air of the gap (`air_integral`), the archive's wedge form (v12_model.h_local, D36) with the
    gap g added to the local distance between the cans, k_air / (g + 2R (1 - cos theta) + r_c), over the archive's
    sector theta < 45 degrees; r_c = k_air / h_c is the contact's resistance and is zero at the gap (A0 item 6), so
    that at g = 0 with the contact restored the form is the archive's exactly (A0 item 10).
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)

LP = V.LP
R = V.R                                    # 10.55 mm, the archive's M50
LZ = V.LZ                                  # 70.1 mm
GAP_M = 3.0e-3                             # Read et al. 2024, Section 2.1 ("a 3 mm gap between adjacent cells")
SECTOR = math.pi / 4                       # the archive's sector of the air path (D36, D6)


def pitch(gap=GAP_M):
    """Centre-to-centre distance of adjacent cells, m."""
    return 2.0 * R + gap


def f_pair(s):
    """View factor between two infinite parallel cylinders of radius R at centre distance s, per unit of one
    cylinder's lateral area (the two-cell study's F_VIEW, D5, D38)."""
    X = s / (2.0 * R)
    return (math.sqrt(X * X - 1.0) + math.asin(1.0 / X) - X) / math.pi


def f_local(theta, s, phi=0.0):
    """The local view factor from N's surface at theta to a cylinder of radius R at distance s in the direction phi:
    the share of the point's hemisphere (in the cross-section, the 2D form, 0.5 (sin hi - sin lo)) that the cylinder
    fills. With s = 2R and phi = 0 it is v12_model.f_local_touch exactly."""
    th = np.asarray(theta, dtype=float)
    px, py = R * np.cos(th), R * np.sin(th)
    cx, cy = s * math.cos(phi), s * math.sin(phi)
    vx, vy = cx - px, cy - py
    d = np.hypot(vx, vy)
    alpha = np.arcsin(np.clip(R / np.maximum(d, 1e-300), -1, 1))
    cos_psi = (np.cos(th) * vx + np.sin(th) * vy) / np.maximum(d, 1e-300)
    psi = np.arccos(np.clip(cos_psi, -1, 1))
    lo = np.maximum(psi - alpha, -math.pi / 2)
    hi = np.minimum(psi + alpha, math.pi / 2)
    return np.where(hi > lo, 0.5 * (np.sin(hi) - np.sin(lo)), 0.0)


def air_integral(t_a, t_b, gap, r_c=0.0, k_air=LP.K_AIR, theta_max=SECTOR):
    """R times the integral over [t_a, t_b] (within the sector) of k_air / (gap + r_c + 2R (1 - cos theta)), W/(m K).
    The antiderivative is the archive's (stage13_section._contact_integral) with Y = gap + r_c in place of k_air/h_c;
    at gap = 0 and r_c = k_air / h_c it is that function exactly."""
    Y = gap + r_c
    if Y <= 0.0:
        raise ValueError("gap + r_c must be positive")
    a = math.sqrt((4 * R + Y) / Y)
    F = lambda t: 2 * k_air * R / math.sqrt(Y * (4 * R + Y)) * math.atan(math.tan(t / 2) * a)
    return F(min(t_b, theta_max)) - F(min(t_a, theta_max))


# ------------------------------------------------------------------------------------------------ the module
def centres(gap=GAP_M):
    """The seven centres in N's frame: [trigger, N, the five other neighbours], with each neighbour's direction to the
    trigger (radians), so that a point at global angle beta on neighbour c lies at theta' = beta - toward[c]."""
    s = pitch(gap)
    T = np.array([s, 0.0])
    out = [("trigger", T, None), ("N", np.array([0.0, 0.0]), 0.0)]
    for k in range(1, 6):
        a = math.pi + k * math.pi / 3.0                  # position round the trigger, from N's side
        C = T + s * np.array([math.cos(a), math.sin(a)])
        toward = math.atan2(T[1] - C[1], T[0] - C[0])
        out.append(("ring%d" % k, C, toward))
    return out


def _blocked(P1, P2, cyl, eps=1e-12):
    """For each pair of points (rows of P1, P2), whether the segment between them passes inside any cylinder of
    radius R centred at the rows of cyl."""
    d = P2 - P1
    L2 = np.einsum("ij,ij->i", d, d)
    out = np.zeros(len(P1), dtype=bool)
    for C in cyl:
        w = C[None, :] - P1
        t = np.clip(np.einsum("ij,ij->i", w, d) / np.maximum(L2, 1e-300), 0.0, 1.0)
        q = P1 + t[:, None] * d - C[None, :]
        out |= np.einsum("ij,ij->i", q, q) < R * R * (1.0 - eps)
    return out


def _pts(n, a=-math.pi, b=math.pi):
    """n midpoints on [a, b] and their weight."""
    h = (b - a) / n
    return a + h * (np.arange(n) + 0.5), h


def ring_kernel(th_faces, gap=GAP_M, n_face=8, occlusion=True):
    """W[j, k] (W per metre per K^4, divided by eps^2 sigma): the radiation that N's face j (th_faces[j] to
    th_faces[j+1], one side of the line of centres, per unit length) receives from the cans of the other five
    neighbours, as the kernel of their surface temperatures mapped onto N's faces k by the ring rule
    (T_c(theta') = T_N(|theta'|)), per unit (T_k^4 - Ta^4). The 2D kernel cos(phi_1) cos(phi_2) / (2 d) ds_1 ds_2 is
    integrated by the midpoint rule with n_face points on each face of N and on each face of every other cell (both
    sides of its own line to the trigger), with every line of sight that another cylinder (the trigger included)
    blocks removed when occlusion is on."""
    th_faces = np.asarray(th_faces, dtype=float)
    nt = len(th_faces) - 1
    W = np.zeros((nt, nt))
    cs = centres(gap)
    allc = np.array([c[1] for c in cs])
    others = [c for c in cs if c[0].startswith("ring")]
    u = (np.arange(n_face) + 0.5) / n_face
    tp = (th_faces[:-1, None] + np.diff(th_faces)[:, None] * u[None, :]).ravel()      # theta' on a face, upper side
    wt = np.repeat(np.diff(th_faces) / n_face, n_face) * R                              # arc length of each point
    kk = np.repeat(np.arange(nt), n_face)
    for j in range(nt):
        ta, tb = th_faces[j], th_faces[j + 1]
        th1 = ta + (tb - ta) * u
        ds1 = R * (tb - ta) / n_face
        P1 = np.stack([R * np.cos(th1), R * np.sin(th1)], 1)
        n1 = np.stack([np.cos(th1), np.sin(th1)], 1)
        for name, C, toward in others:
            blockers = [allc[m] for m in range(len(allc)) if not np.allclose(allc[m], C)
                        and not np.allclose(allc[m], [0.0, 0.0])]
            for side in (1.0, -1.0):
                b = toward + side * tp
                P2 = C[None, :] + R * np.stack([np.cos(b), np.sin(b)], 1)
                n2 = np.stack([np.cos(b), np.sin(b)], 1)
                for i in range(n_face):
                    v = P2 - P1[i][None, :]
                    d = np.hypot(v[:, 0], v[:, 1])
                    c1 = (v @ n1[i]) / d
                    c2 = -np.einsum("ij,ij->i", v, n2) / d
                    ok = (c1 > 0) & (c2 > 0)
                    if occlusion and ok.any():
                        idx = np.nonzero(ok)[0]
                        bl = _blocked(np.repeat(P1[i][None, :], len(idx), 0), P2[idx], blockers)
                        ok[idx[bl]] = False
                    kern = np.where(ok, c1 * c2 / (2.0 * d), 0.0) * wt * ds1
                    W[j] += np.bincount(kk, weights=kern, minlength=nt)
    return W


def trigger_view_numeric(th_faces, gap=GAP_M, n_face=8, n_other=4000, occlusion=False):
    """The view factor from each of N's faces to the trigger, by the same numerical integration: returns (the local
    value averaged over each face, the total F over N's whole lateral surface)."""
    th_faces = np.asarray(th_faces, dtype=float)
    nt = len(th_faces) - 1
    cs = centres(gap)
    T = cs[0][1]
    blockers = [c[1] for c in cs[2:]]
    b, hb = _pts(n_other)
    P2 = T[None, :] + R * np.stack([np.cos(b), np.sin(b)], 1)
    n2 = np.stack([np.cos(b), np.sin(b)], 1)
    out = np.zeros(nt)
    for j in range(nt):
        ta, tb = th_faces[j], th_faces[j + 1]
        th1 = ta + (tb - ta) * (np.arange(n_face) + 0.5) / n_face
        acc = 0.0
        for t1 in th1:
            P1 = np.array([R * math.cos(t1), R * math.sin(t1)])
            n1 = np.array([math.cos(t1), math.sin(t1)])
            v = P2 - P1[None, :]
            d = np.hypot(v[:, 0], v[:, 1])
            c1 = (v @ n1) / d
            c2 = -np.einsum("ij,ij->i", v, n2) / d
            ok = (c1 > 0) & (c2 > 0)
            if occlusion and ok.any():
                idx = np.nonzero(ok)[0]
                bl = _blocked(np.repeat(P1[None, :], len(idx), 0), P2[idx], blockers)
                ok[idx[bl]] = False
            acc += float(np.sum(np.where(ok, c1 * c2 / (2.0 * d), 0.0)) * hb * R)
        out[j] = acc / n_face
    dth = np.diff(th_faces)
    F = float(np.sum(out * dth)) / math.pi        # the half section stands for the whole, by symmetry
    return out, F


def check_view(gap=GAP_M, n=4000, tol_rel=1.0e-3):
    """A0 item 10's second check: the analytic two-cylinder view factor and its local distribution against the
    numerical integration of the 2D kernel, two cylinders alone. Passes when the total agrees within tol_rel of the
    analytic value and the local value within tol_rel of the largest local value at every one of n points."""
    s = pitch(gap)
    th = np.linspace(0.0, math.pi, 721)
    faces = np.linspace(0.0, math.pi, 361)
    num_face, F_num = trigger_view_numeric(faces, gap, n_face=4, n_other=n)
    f_an = f_local(0.5 * (faces[:-1] + faces[1:]), s)
    # the analytic face averages, by 64-point Gauss on each face
    x, w = np.polynomial.legendre.leggauss(64)
    an_face = np.array([0.5 * float(np.sum(w * f_local(0.5 * (a + b) + 0.5 * (b - a) * x, s)))
                        for a, b in zip(faces[:-1], faces[1:])])
    F_an = f_pair(s)
    F_int = float(np.sum(an_face * np.diff(faces))) / math.pi
    err_F = abs(F_num - F_an) / F_an
    err_loc = float(np.max(np.abs(num_face - an_face))) / float(np.max(an_face))
    return {"gap_m": gap, "s_m": s, "X": s / (2 * R), "F_analytic": F_an, "F_analytic_from_local": F_int,
            "F_numeric": F_num, "rel_err_F": err_F, "max_rel_err_local": err_loc, "n": n, "tol_rel": tol_rel,
            "passed": bool(err_F <= tol_rel and err_loc <= tol_rel and abs(F_int - F_an) / F_an <= tol_rel)}
