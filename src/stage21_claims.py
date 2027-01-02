"""Stage 21 (Brief 49), Part A0 items 1 and 2: the brief's statements and what the study has already seen of the three
sets, each read again from the committed records. Writes results/stage21_brief_claims.json. Standard library only; no
source outside the repository is opened, and of an outcome that the record holds only that it is there is written.
Usage: python3 src/stage21_claims.py"""
import csv
import json
import os
import re
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
P = lambda *a: os.path.join(ROOT, *a)
J = lambda *a: json.load(open(P(*a)))
T = lambda *a: open(P(*a), encoding="utf-8").read()


def parameters():
    """The values of the brief's list as manuscript/data/parameters.csv holds them (its first number of each cell)."""
    want = {"Cell diameter (can outer surface); radius R = D/2": "21.1", "Cell length (mid-length z = 35.05 mm)": "70.1",
            "Can wall thickness (the can is a shell on the roll's outer nodes)": "0.25",
            "Roll conductivity across the layers (radial)": "1.3",
            "Roll conductivity along the layers (axial and azimuthal)": "25",
            "Cell heat capacity (lumped neighbour; lumped trigger; total of the resolved neighbour)": "61.75",
            "Reference cell mass of the kinetics (the source paper's 25 Ah NCM cell)": "720",
            "Propagation level (C1: the hot spot; C2: the lumped neighbour); a run stops at its crossing": "255.7",
            "Separator melting level (C4, C5, C7; the event's timing)": "138.5",
            "Stored electrical energy released as the internal-short event": "65520",
            "Trigger energy, Stage 5 and Stage 6's matched case": "33222.9"}
    rows = {r["quantity"]: r for r in csv.DictReader(open(P("manuscript", "data", "parameters.csv"), encoding="utf-8"))}
    out = {}
    for q, v in want.items():
        got = rows[q]["value"]
        out[q] = {"brief": v, "record": got[:60], "unit": rows[q]["unit"], "agrees": got.replace(",", "").startswith(v)}
    return out, rows


def main():
    out = {}
    dec = T("DECISIONS.md")
    # entries above D261 are this stage's own, so the count is taken of the text before them
    nums = [int(x) for x in re.findall(r"^D(\d+)\.", dec, re.M)]
    out["last_decision_before_stage21"] = max(n for n in nums if n < 262)
    out["parameters"], rows = parameters()
    s14 = list(csv.DictReader(open(P("results", "stage14_inputs.csv"))))
    by = {r[list(r)[0]]: r for r in s14}
    out["databank"] = {"largest_body_J": float(by["db_Ebody_max"]["value"]), "median_ejected_J": float(by["db_Eej_median"]["value"])}
    syn = J("results", "stage20_synthesis.json")
    t = syn["table"]
    out["synthesis"] = {r: [t["%s|L%d" % (r, i)]["verdict"] for i in range(1, 7)] for r in ("R1", "R2", "R3")}
    out["synthesis_refuted_by"] = syn["refuted_by"]
    out["whole_cells_in_time"] = [t["R1|L2"]["by_the_peak"], t["R1|L2"]["of"]]
    out["events"] = {k: t["R3|L2"][k] for k in ("one_event", "two_events", "not_determinable")}
    out["registry"] = J("results", "stage20_registry_totals.json")["with_stage20"]
    sc = J("results", "stage19_scorecard.json")
    out["stage19_band_holds_12_of_18_in_README"] = "holds 12 of the eighteen measured maxima" in T("README.md")
    out["stage19_scorecard_entries"] = len(sc.get("predictions", sc))
    state = T("stage20_state.md")
    blk = state.split("## What a test would have to record")[1].split("##")[0]
    out["what_a_test_would_record_items"] = len(re.findall(r"^\d+\. ", blk, re.M))
    # the sets
    s20 = T("inputs", "stage20", "survey.json")
    S = json.loads(s20)
    lao = [x for x in S["sources"] if x["key"] == "Lao2020"][0]
    need = {"cell": "LR2170SF", "capacity": "4500", "can": "0.22 mm", "can2": "0.30 mm", "soc": "100 % SOC", "module": "27P6S",
            "gap": "2.5 mm", "holder": "ABS", "cooling": "aluminium water pipe", "sensors": "T1-T7"}
    out["lao2020"] = {"setup_holds": {k: v in lao["setup"] for k, v in need.items()},
                      "figures_withheld": [o["figure_or_table"] for o in lao["outcomes_withheld"]],
                      "plots_and_fig1_not_seen": "neither the plots nor the geometry in Fig. 1 seen" in lao["how_read"],
                      "count_of_module_tests_was_printed_to_the_reader": "Table II" in lao["accident"],
                      "its_value_is_in_the_record": False if "Value not repeated here" in lao["accident"] else None,
                      "single_cell_ruptures_are_in_the_record": any("share of single cells" in i["what"] for i in lao["inputs"])}
    out["chen2026"] = {"in_D252": "128144" in dec, "in_stage20_survey_json": "128144" in s20,
                       "in_stage14_survey": "128144" in T("results", "stage14_survey.json"),
                       "in_stage10_survey": "128144" in T("results", "stage10_survey.json")}
    arc = [r for r in csv.DictReader(open(P("results", "stage3_v4_arc_draws.csv"))) if r["class"] == "main_cluster"]
    low = lambda k: (lambda v: [len(v), st.mean(v), st.mean(v) - 2 * st.stdev(v)])([float(r[k]) for r in arc if r[k]])
    out["level_by_the_study_s_own_emulation"] = {          # [draws, mean, mean less two standard deviations], C
        "source_mean_and_lower_end_C": [278.9, 278.9 * (1 - 0.1665 / 2)],
        "at_1_C_per_min": low("T_on_C"), "at_1_C_per_s": low("T_at_1_C_per_s_C")}
    comp = T("manuscript", "data", "comparators.md")
    tests = re.findall(r"^\| P42A, (?:parallel|series) .*$", comp, re.M)
    named = [x for r in tests for x in re.findall(r"\b([PS][TP]\d) (\d+|none)", r)]
    surv = [d for d in J("results", "stage10_survey.json")["datasets"] if "P42A" in d.get("name", "")]
    out["p42a"] = {"tests_with_their_outcome_in_the_record": len(named),
                   "of_which_with_a_time": sum(v != "none" for _, v in named),
                   "where": "manuscript/data/comparators.md, paper 11 (Fransson et al. 2024, Tables 1 and 2)",
                   "maxima_in_the_record": bool(re.search(r"P42A[^\n]*maxim[^\n]*\d{3}", comp)),
                   "D33_says_the_paper_gives_no_state_of_charge_and_no_ambient": "It does not report the state of charge, the tab "
                   "material and dimensions, the holder's material, the ambient temperature" in dec,
                   "breach_times_of_the_2023_pair_in_the_record": "fr2023_breach_time" in T("results", "stage14_inputs.csv"),
                   "stage10_entry_covered_by_parameters": [d.get("covered_by_study_parameters") for d in surv]}
    out["stage18_share_of_median_ejected"] = {"README_median_J": 5911.4, "share": 5911.4 / out["databank"]["median_ejected_J"]}
    d261 = dec[dec.index("D261. The runs"):]
    out["two_unfinished_searches"] = {"stopped_by_hand_longest_run": re.search(r"the longest-running after ([^.]*)\.", d261).group(1),
                                      "five_hours_is_an_estimate_for_one_run": "one run alone asks five hours or more" in d261}
    out["d252_5_quote"] = "a prediction would need invented values" in dec
    out["not_in_the_brief_s_list_but_taken_by_the_model"] = {
        q: {"value": rows[q]["value"][:80], "unit": rows[q]["unit"]} for q in (
            "Can thermal conductivity (conduction along the shell)", "Can mass and specific heat (held fixed in every draw; spread over the outer nodes by area)",
            "Cell mass (jelly roll 56 g plus can 9 g)", "Air conductivity in the wedge", "Emissivity of both cans",
            "Room convection coefficient (outside the facing sector)", "Release durations, Stage 6 on (the median is the release of every run from Stage 7 on, and the length of the event and of the delivery)",
            "Initial SEI amount (dimensionless)")}
    with open(P("results", "stage21_brief_claims.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1, ensure_ascii=False))
