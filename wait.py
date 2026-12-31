#!/usr/bin/env python3
"""wait.py: wait for the owner's question, print it and exit. For an agent on this machine, for example Claude Code: run it in the background, and again after every question.
  python3 wait.py [--seconds 3000]     prints the question; nothing came: "quiet", exit code 3
While it waits, the Communicator shows the agent as ready. A question is handed over once."""
import fcntl, json, os, re, sys, time

import hran


def odin():
    """Print the oldest question and only then remove it: stopped halfway, it comes again instead of getting lost."""
    try:
        im = sorted(x for x in os.listdir(hran.VHOD) if re.fullmatch(r"\d{13}-v-[0-9a-f]{16}\.json", x))
    except FileNotFoundError:
        return False
    if not im:
        return False
    z = os.open(os.path.join(hran.VHOD, ".zamok"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(z, fcntl.LOCK_EX)                             # two are waiting: the question goes to one
        for x in im:
            p = os.path.join(hran.VHOD, x)
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
            except FileNotFoundError:
                continue
            print(d["slova"], flush=True)
            os.unlink(p)
            return True
        return False
    finally:
        os.close(z)


def main():
    s = int(sys.argv[2]) if len(sys.argv) == 3 and sys.argv[1] in ("--seconds", "--sekund") and sys.argv[2].isdigit() else 3000
    hran.papki()
    znak, do, tr = os.path.join(hran.VHOD, ".zhdet"), time.monotonic() + s, 0
    while time.monotonic() < do:
        if time.monotonic() > tr:
            with open(znak, "w"):
                pass
            os.utime(znak)
            tr = time.monotonic() + 15
        if odin():
            return 0
        time.sleep(0.3)
    print("quiet")
    return 3


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
