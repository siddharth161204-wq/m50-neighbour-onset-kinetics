#!/usr/bin/env python3
"""The bundle the laptop runs Stage 19 from (Brief 40; DECISIONS.md D243, built as D222 (2) built Stage 18's).

The tree of one commit by `git archive`, the folders `results/*_series` of the earlier stages left out, and the
published two-cell solver added at external/m50-two-cell-pilot/src/lumped_two_cell.py, the only file of that
repository the laptop's runs import. The zip is written with its names sorted, one fixed date and fixed modes, so that
the same commit gives the same file.

Usage: python3 src/stage19_bundle.py COMMIT OUT.zip
"""
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
SOLVER_REL = "external/m50-two-cell-pilot/src/lumped_two_cell.py"
SOLVER_SHA256 = "2e514aa1e25a3eb712499d86fe9aac53af77fa9689c83fff300ced606ed05488"      # m50-two-cell-pilot v1.0.0
DATE = (2026, 1, 1, 0, 0, 0)


def left_out(name):
    """The earlier stages' series folders, results/<name>_series/..., which no run of Stage 19 reads."""
    parts = name.split("/")
    return len(parts) > 2 and parts[0] == "results" and parts[1].endswith("_series")


def members(commit):
    tar = subprocess.run(["git", "-C", REPO, "archive", "--format=tar", commit], check=True,
                         stdout=subprocess.PIPE).stdout
    out = {}
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        for m in t.getmembers():
            if m.isfile() and not left_out(m.name):
                out[m.name] = t.extractfile(m).read()
    solver = open(os.path.join(REPO, SOLVER_REL), "rb").read()
    if hashlib.sha256(solver).hexdigest() != SOLVER_SHA256:
        raise SystemExit("the solver in external/ is not the published one")
    out[SOLVER_REL] = solver
    return out


def write(files, path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def main(commit, path):
    files = members(commit)
    write(files, path)
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print("%s: %d files, %d bytes, sha256 %s" % (path, len(files), os.path.getsize(path), h))
    return h


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
