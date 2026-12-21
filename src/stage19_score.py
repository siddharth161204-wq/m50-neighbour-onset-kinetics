#!/usr/bin/env python3
"""Stage 19's scoring, as predictions_stage19.md names it (Brief 40; D241): it runs the analysis, whose functions
score_a, score_b, score_c and score_11_12 (src/stage19_analysis.py, committed with D243 before any joint draw ran) score
P0 to P12 from the run records by the pass rules of the predictions file, and writes results/stage19_partA.json,
stage19_partB.json, stage19_partC.json and stage19_scorecard.json.

Run: python3 src/stage19_score.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage19_analysis as AN              # noqa: E402

if __name__ == "__main__":
    AN.main()
