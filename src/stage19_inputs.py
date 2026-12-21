"""Stage 19 (Brief 40): the inputs every Stage 19 module shares (DECISIONS D234 to D237), each from the paper of
Read, Jones and Marco (2024) (`inputs/read2024/`, credited under CC BY 4.0), from the archive, or from a published
source read and cited in `inputs/read2024/SOURCES.md`. Nothing here is fitted to a neighbour.

  The tests: Tables 1 to 4 (`inputs/read2024/read2024_tests.csv`).
  The ambient of each test: the first readings of Fig. 4 (`inputs/read2024/fig4_digest.json`), a bracket of the
    figure's resolution about their median (D235 (1)).
  The convection: [4.80, 10.0] W/(m2 K): the textbook correlation for laminar natural convection on a vertical
    surface (Lienhard and Lienhard, A Heat Transfer Textbook, 6th ed., eqn (8.13a)) at the cell's height and a
    temperature difference of 10 K, air at 308 K from the book's Example 8.1; and the archive's 10 (D235 (2)).
  The emissivity: [0.80, 0.95], lacquer at 40 C in the same book's Table 10.1; 0.80 is the archive's (D235 (3)).
  FR4: no conduction, or the two end sheets conducting in their plane at 1.059 W/(m K) (F. Sarvar, N.J. Poole, P.A. Witting,
    J. Electron. Mater. 19 (1990) 1345), 5 mm thick (the paper), between the trigger's and each neighbour's
    footprint by the shape factor of two circles in a plate (D235 (4)).
  The thermocouple: Stage 10's three angles on the section's can nodes (D235 (5)).
  The trigger: the archive's release, 21.3865 s; its body energy fitted to each test's Table 2 maximum on [0,
    110,833.0 J] (D64), beside Stage 12's cap of 33,222.9 J (D122 (1)) where the fit exceeds it (D236).
  The pulses: the archive's triangular 21.3865 s, and a triangular 5 s pulse, the longest of Table 4's times (D237).
  The draws: Stage 18's 100 joint draws (`results/stage18_design.json`), their kinetics and roll (D237 (4)).
"""
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v12_model as V                      # noqa: E402  (unchanged)
import stage13_inputs as IN13              # noqa: E402  (unchanged)
import stage15_inputs as IN15              # noqa: E402  (unchanged)
import stage19_geometry as G               # noqa: E402

LP = V.LP
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
READ = os.path.join(ROOT, "inputs", "read2024")
K0 = 273.15

# ------------------------------------------------------------------------------------------------ the brackets
CC_DT_K = 10.0                              # the temperature difference at which eqn (8.13a) is read
AIR_308K = {"Pr": 0.710, "nu": 1.643e-5, "alpha": 2.315e-5, "k": 0.02672, "beta": 0.00325}   # Example 8.1


def churchill_chu(dT=CC_DT_K, L=G.LZ, g=9.80665, air=AIR_308K):
    """Lienhard and Lienhard eqn (8.13a): Nu_L = 0.68 + 0.670 Ra_L^(1/4) / [1 + (0.492/Pr)^(9/16)]^(4/9); h = Nu k/L."""
    Ra = g * air["beta"] * dT * L ** 3 / (air["nu"] * air["alpha"])
    Nu = 0.68 + 0.670 * Ra ** 0.25 / (1.0 + (0.492 / air["Pr"]) ** (9.0 / 16.0)) ** (4.0 / 9.0)
    return Nu * air["k"] / L


H_CONV_BRACKET = (round(churchill_chu(), 3), LP.H_CONV)          # (4.803, 10.0) W/(m2 K)
EPS_BRACKET = (0.80, 0.95)                                       # Table 10.1, lacquer at 40 C; 0.80 the archive's
K_FR4_IN_PLANE = 1.059                                           # W/(m K), Sarvar et al. (1990), along the plane
T_FR4 = 5.0e-3                                                   # m, the paper's Section 2.1
N_FR4_SHEETS_AT_ENDS = 2                                         # sheet 1 below the cells, sheet 3 above (Fig. 1)


def g_fr4_sheet(gap=G.GAP_M, k=K_FR4_IN_PLANE, t=T_FR4):
    """In-plane conductance (W/K) of one sheet between two circles of radius R at the module's pitch, held at their
    cells' temperatures through the sheet's thickness: k t 2 pi / arccosh((s^2 - 2R^2) / (2R^2))."""
    s = G.pitch(gap)
    return k * t * 2.0 * math.pi / math.acosh((s * s - 2.0 * G.R ** 2) / (2.0 * G.R ** 2))


G_FR4_W_PER_K = N_FR4_SHEETS_AT_ENDS * g_fr4_sheet()            # 0.0631 W/K per neighbour
FR4_CASES = {"none": 0.0, "ends": G_FR4_W_PER_K}
TC_ANGLES = ("facing", "right", "away")

# ------------------------------------------------------------------------------------------------ the trigger
TAU_TRIGGER = IN15.TAU_TRIGGER                                   # 21.3865 s
E_FIT_HI_J = 110833.0                                            # D64: RUN197's corrected total, the fit's upper end
E_CAP_J = 33222.9                                                # D122 (1): Stage 12's cap, the Databank's largest body
E_EJECTED_MEDIAN_J = 76741.25                                    # D122 (2): the calorimetry's median ejected energy
E_EJECTED_RANGE_J = (64159.77, 89337.78)                         # D122 (2): its range over the ten nail tests
T_LEVEL = IN15.T_LEVEL                                           # 528.83 K, C8's level
T_END = IN15.T_END                                               # 900 s, C8 is read within it
T_END_PASSIVE = 1200.0                                           # D237 (1): a passive run, past C8's window
CRITERION_C = 132.0                                              # the paper's criterion (Section 3.2, eqn (1))

# ------------------------------------------------------------------------------------------------ the pulses
TAU_SHORT = 5.0                                                  # D237 (2): Table 4's longest time
PULSES = {"tri21": TAU_TRIGGER, "tri5": TAU_SHORT}


def tests():
    """{test: {"trigger_max_C", "rupture", "neighbours": {cell: {"max_C", "time_s"}}}} from the paper's tables."""
    out = {}
    for r in csv.DictReader(open(os.path.join(READ, "read2024_tests.csv"))):
        t, c = int(r["test"]), int(r["cell"])
        d = out.setdefault(t, {"neighbours": {}, "rupture": None, "trigger_max_C": None})
        if c == 1:
            d["trigger_max_C"] = float(r["max_C"])
            d["rupture"] = r["sidewall_rupture"] == "yes"
        else:
            d["neighbours"][c] = {"max_C": float(r["max_C"]), "time_s": int(r["time_s"]) if r["time_s"] else None}
    return out


def ambient(test):
    """The test's ambient: the median of Fig. 4's first readings and the bracket of the figure's resolution about it,
    as levels (low, central, high) in C."""
    d = json.load(open(os.path.join(READ, "fig4_digest.json")))["ambient"][str(test)]
    c, u = d["median_C"], d["u_K"]
    return {"central_C": c, "u_K": u, "levels_C": (c - u, c, c + u)}


# ------------------------------------------------------------------------------------------------ the draws
def draws(n=100):
    """Stage 18's first n joint draws, as the gap section takes them: the kinetics and the roll (no contact)."""
    D = json.load(open(os.path.join(RES, "stage18_design.json")))
    out = []
    for d in D["draws"][:n]:
        out.append({"i": d["i"], "kin": list(d["kin"]), "k_r": d["k_r"], "k_z": d["k_z"], "c_roll": d["c_roll"]})
    return out


NOMINAL = {"i": "nominal", "kin": "mean", "k_r": None, "k_z": None, "c_roll": None}


def configs():
    """The 24 bracket corners of D235: (ambient level 0..2, convection, emissivity, FR4 case). The central
    configuration is (1, 10.0, 0.80, "none"): the archive's convection and emissivity, no FR4 conduction."""
    out = []
    for a in (0, 1, 2):
        for h in H_CONV_BRACKET:
            for e in EPS_BRACKET:
                for f in ("none", "ends"):
                    out.append({"amb": a, "h": h, "eps": e, "fr4": f})
    return out


CENTRAL = {"amb": 1, "h": LP.H_CONV, "eps": LP.EPS, "fr4": "none"}
