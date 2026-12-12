"""Stage 18: the laptop's records brought into the repository, as Stage 17's were (D207 (1)).

  python3 src/stage18_merge.py PATH/results_stage18_laptop.zip     checks, extracts, copies in, compares, and
                                                                    writes results/stage18_merge.json

The zip is what `stage18_laptop.make_zip` writes: Part A's and Part D's searches and runs, Part D's warm-ups, the
logs, the lock, the check and the joint draws' ignition temperatures, each under its path in the repository. Before
anything is written every name is checked: it must be one of those files, with no absolute path, no step out of its
directory, no backslash, no link and no name twice. The files are then extracted into a new, empty directory, copied
into the repository where none of them is already there, and each copy is read back and compared with the zip's
bytes. Nothing in the zip is run or imported, and a record is read only after the merge.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
RECORD = os.path.join(REPO, "results", "stage18_merge.json")
MAX_BYTES = 4 * 2 ** 30            # the files of one zip, unpacked: far above what the runs write (tens of MB)

ALLOWED = tuple(re.compile(p) for p in (
    r"results/stage18_runs/parta/(srch|runs)_w[0-9]+\.jsonl",
    r"results/stage18_runs/partd/(srch|runs)_w[0-9]+\.jsonl",
    r"results/stage18_runs/partd/warm_up_w[0-9]+\.json",
    r"results/stage18_logs/laptop_[A-Za-z0-9_.-]+\.log",
    r"results/stage18_laptop_workers\.json",
    r"results/stage18_laptop_check\.json",
    r"results/stage18_tign\.json(\.failed\.txt)?",
))


def _is_link(info):
    return ((info.external_attr >> 16) & 0o170000) == 0o120000


def problems(infos):
    """What stands against merging a zip with these members (`zipfile.ZipInfo`), one line each; none if it may be
    merged."""
    out, seen, total = [], set(), 0
    if not infos:
        return ["the zip holds no file"]
    for info in infos:
        name = info.filename
        if name.lower() in seen:
            out.append("%r is in the zip twice" % name)
        seen.add(name.lower())
        if _is_link(info):
            out.append("%r is a link" % name)
        if "\\" in name:
            out.append("%r holds a backslash" % name)
        elif name.startswith("/") or ":" in name:
            out.append("%r is an absolute path" % name)
        elif any(part in ("..", ".", "") for part in name.split("/")):
            out.append("%r leads out of its directory or names one" % name)
        elif not any(p.fullmatch(name) for p in ALLOWED):
            out.append("%r is not one of the files the laptop's window sends" % name)
        total += info.file_size
    if total > MAX_BYTES:
        out.append("the zip's files unpack to %d bytes, more than the %d allowed" % (total, MAX_BYTES))
    return out


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "xb") as fh:               # never over a file that is there
        fh.write(data)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def merge(zip_path, repo, into):
    """Brings the zip's files into repo by way of the directory `into`, which must be new or empty. Returns the
    record: the zip's name, size and SHA-256, and each file's. Refuses, before anything is written, a zip with a
    problem (ValueError), a file already in repo and a directory `into` that holds anything (FileExistsError); a
    copy that does not read back as the zip's bytes is a RuntimeError."""
    raw = open(zip_path, "rb").read()
    with zipfile.ZipFile(zip_path) as z:
        infos = z.infolist()
        bad = problems(infos)
        if bad:
            raise ValueError("the zip is not merged: " + "; ".join(bad))
        names = sorted(i.filename for i in infos)
        there = [n for n in names if os.path.lexists(os.path.join(repo, *n.split("/")))]
        if there:
            raise FileExistsError("already in the repository, nothing is merged: " + ", ".join(there))
        if os.path.lexists(into) and (not os.path.isdir(into) or os.listdir(into)):
            raise FileExistsError("the directory to extract into is not empty: %s" % into)
        data = {n: z.read(n) for n in names}
    if sum(len(v) for v in data.values()) > MAX_BYTES:
        raise ValueError("the zip is not merged: its files unpack to more than the %d bytes allowed" % MAX_BYTES)
    for n in names:
        _write(os.path.join(into, *n.split("/")), data[n])
    files = []
    for n in names:
        target = os.path.join(repo, *n.split("/"))
        _write(target, open(os.path.join(into, *n.split("/")), "rb").read())
        back = open(target, "rb").read()
        if back != data[n]:
            raise RuntimeError("the copy of %s in the repository is not what the zip holds" % n)
        files.append({"name": n, "bytes": len(back), "sha256": _sha(back)})
    return {"zip": {"name": os.path.basename(zip_path), "bytes": len(raw), "sha256": _sha(raw)},
            "files": files, "extracted_into": into,
            "merged_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("--into", default=None, help="a new, empty directory to extract into")
    a = ap.parse_args()
    into = a.into or os.path.join(os.path.dirname(os.path.abspath(a.zip)),
                                  "stage18_laptop_extracted_%s" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
    if os.path.lexists(RECORD):
        sys.exit("results/stage18_merge.json is there already: a zip has been merged")
    rec = merge(a.zip, REPO, into)
    with open(RECORD, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print("merged %d files (%d bytes) from %s, sha256 %s" % (len(rec["files"]), sum(f["bytes"] for f in rec["files"]),
                                                             rec["zip"]["name"], rec["zip"]["sha256"]))


if __name__ == "__main__":
    main()
