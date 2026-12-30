#!/usr/bin/env python3
"""Stage 20 on the laptop with the jobs left shared by all the workers (30 December 2026).

stage20_run.py gives worker k of n the jobs whose number leaves k over n, so that a worker whose share is finished ends
while others still have hours to go. This file starts the same launcher and the same workers from outside repo20 and
changes one thing: a worker takes the next job that nobody has taken since this start. It takes it by making an empty
file named after the job, which only one process can do. The jobs, their order, the calculation, the records and the
pause are stage20_run.py's own; no file of repo20's code is changed. The records go to
results/stage20_runs/<part>/wL<k>_0.jsonl, and the taken-job files to results/stage20_logs/taken_<start>/.
Usage: python share_stage20_run.py REPO | REPO worker K TAKEN draws
"""
import hashlib
import os
import sys
import time

REPO = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(REPO, "src"))


def take(folder, job_id):
    """True for the one process that takes this job."""
    path = os.path.join(folder, hashlib.sha256(job_id.encode()).hexdigest()[:32])
    for _ in range(240):
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except FileExistsError:
            return False
        except PermissionError:                # another program holds the folder for a moment
            time.sleep(0.25)
    raise PermissionError(path)


def worker(k, folder, which):
    import stage20_run as Q
    every = Q.jobs

    def mine(part, which_, maxdraw=100):
        done = Q.recorded(part)
        for job in every(part, which_, maxdraw):
            if job["id"] not in done and not os.path.exists(Q.STOP) and take(folder, job["id"]):
                yield job
    Q.jobs = mine
    for m in (range(10, 101, 10) if which == "draws" else (1,)):          # the order of stage20_run.py's chain
        for part in ("Ba", "Bc", "Bb", "D"):
            Q.work(part, 0, 1, which, "wL%d_" % k, m)


def launcher():
    import stage20_laptop as L
    start = L.L5.py

    def py(args, log, flags=0):
        if args[:2] != ["stage20_run.py", "chain"]:
            return start(args, log, flags)
        folder = os.path.join(L.LOGS, "taken_" + os.path.basename(log).split("_")[1])
        os.makedirs(folder, exist_ok=True)
        return start([os.path.abspath(__file__), REPO, "worker", args[2], folder, args[4]], log, flags)
    L.L5.py = py
    sys.argv[1:] = []
    return L.main()


if __name__ == "__main__":
    if len(sys.argv) > 2:
        worker(int(sys.argv[3]), sys.argv[4], sys.argv[5])
    else:
        sys.exit(launcher())
