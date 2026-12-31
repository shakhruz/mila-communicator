#!/usr/bin/env python3
"""./kom <word>
  key         put the Gemini key into a closed file. Typed blind, by a person: an agent is never shown it
  key --off   take the key away: the voice is off, writing works
  signin      a one-time link: open it on your own phone and use your fingerprint or face. 15 minutes; --hours 24 for up to 72 hours. A new link puts out the older ones
  revoke      forget every passkey and close every sign-in
  agents      who is connected
  add "Name" --file <path> [--about "…"] [--language en] [--panels <file.json>]
              connect an agent without the screen: its address and token go into that new closed file. For whoever runs this machine
  remove "Name"  disconnect an agent at once
  check       is everything alive: settings, key, model, server, the address from outside, sign-in
  test        put a test question to the agent on this machine and wait a minute for its answer"""
import getpass, json, os, socket, stat, sys, time, urllib.error, urllib.request

import nastrojki as N

ZN = {True: "ok  ", False: "FIX ", None: "note"}


def otkryt(url, sek=10):
    class Net(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    try:
        with urllib.request.build_opener(Net).open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (communicator check)"}), timeout=sek) as o:
            return o.status, o.read(200000)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (OSError, ValueError) as e:
        return 0, str(getattr(e, "reason", e))[:120].encode()


def key():
    import hran
    hran.papki()
    if sys.argv[2:] == ["--off"]:
        try:
            os.unlink(N.KLYUCH)
        except FileNotFoundError:
            pass
        print("The key is removed. The voice is off, writing works.")
        return 0
    k = (getpass.getpass("Gemini key (paste it and press Enter, it is not shown): ") if sys.stdin.isatty() else sys.stdin.readline()).strip()
    if not 20 <= len(k) <= 200 or not k.isascii() or any(c.isspace() for c in k):
        print("This does not look like a key. Nothing is written.")
        return 2
    hran.zapis(N.KLYUCH, k.encode())
    print("Written, only you can read the file. Next: ./kom check")
    return 0


def check():
    import agenty, vhod
    ok = [True]

    def s(r, chto, delat=""):
        ok[0] = ok[0] and r is not False
        print(ZN[r], chto + (f": {delat}" if delat and r is not True else ""))
    b = N.beda()
    s(not b, "settings", "; ".join(b))
    if b:
        return 1
    try:
        st = os.stat(N.KLYUCH)
        s(st.st_uid == os.getuid() and not st.st_mode & 0o077, "the Gemini key is in a closed file", "chmod 600 " + N.KLYUCH)
        import server
        try:
            m = {x["name"]: x.get("supportedGenerationMethods", []) for x in server.gemini("GET", "/v1beta/models?pageSize=1000").get("models", [])}
            zh = sorted(k for k, v in m.items() if "bidiGenerateContent" in v)
            s(N.MODEL in zh, "the key works, the model is " + N.MODEL, "this key can talk through: " + (", ".join(zh) or "nothing") + "; put one into COMM_MODEL")
        except Exception as e:
            s(False, "Gemini answers", str(e)[:120] if isinstance(e, RuntimeError) else type(e).__name__)
    except OSError:
        s(None, "no Gemini key, the voice is off, writing works", "to turn the voice on: ./kom key")
    kod, t = otkryt(f"http://127.0.0.1:{N.PORT}/health", 5)
    s(kod == 200 and b'"communicator"' in t, f"the server on 127.0.0.1:{N.PORT}", f"another program answers there: put a free port into COMM_PORT (ss -ltn shows the taken ones) and restart {N.SLUZHBA}" if kod else f"systemctl --user status {N.SLUZHBA}")
    if not N.LOKALNO:
        kod, t = otkryt(N.ADRES + "/")
        s(kod == 200 and b"kom.js" in t, N.ADRES + " opens from outside", f"answer {kod or t.decode(errors='replace')}: check the domain name, https and the proxy")
        kod, _ = otkryt(N.ADRES + "/api/vse")
        s(kod == 401, "closed from outside without a sign-in", f"answer {kod}, expected 401")
        try:
            otkr = False
            for a in [i[4][0] for i in socket.getaddrinfo(N.DOMEN, N.PORT, type=socket.SOCK_STREAM)][:2]:
                try:
                    socket.create_connection((a, N.PORT), timeout=3).close()
                    otkr = True
                except OSError:
                    pass
            s(not otkr, f"port {N.PORT} is closed from outside", "the server listens on 127.0.0.1 only; somebody forwarded the port")
        except OSError:
            pass
    n = vhod.skolko()
    s(True if n else None, f"passkeys: {n}", "./kom signin")
    a = len(agenty.spisok())
    s(True if a else None, f"agents: {a}", "press Add agent on the page")
    print("RESULT:", "all is well" if ok[0] else "there is something to fix")
    return 0 if ok[0] else 1


def test():
    import hran
    if not N.AGENT:
        print("No agent on this machine: COMM_LOCAL_AGENT is empty. Agents connected by a code are tested by writing to them on the page.")
        return 1
    id_ = hran.sprosit(hran.DOMA, "pismo", "Connection check: answer with one word.")
    print("Question", id_, "is waiting for an answer through say.py…")
    t = time.monotonic()
    while time.monotonic() - t < 60:
        o = hran.otvet(id_)
        if o:
            print(f"ok   answered in {time.monotonic() - t:.0f} s:", o["tekst"][:200])
            return 0
        time.sleep(0.5)
    print("FIX  no answer in a minute: the agent is not waiting. See INSTALL.md, An agent on this machine")
    return 1


def signin():
    import vhod
    a = sys.argv[2:]
    if a and not (len(a) == 2 and a[0] == "--hours" and a[1].isdigit() and 1 <= int(a[1]) <= 72):
        print("./kom signin [--hours 1…72]")
        return 2
    b = N.beda()
    if b:
        print("Settings first:", "; ".join(b))
        return 1
    m = int(a[1]) * 60 if a else 15
    print(f"Open it on your own phone or computer. It works once, for {a[1] + ' h' if a else '15 minutes'}; older links no longer work:\n{N.ADRES}/#signin={vhod.ssylka(m)}")
    return 0


def revoke():
    import vhod
    print("Passkeys forgotten:", vhod.otozvat(), "· every sign-in is closed. A new link: ./kom signin")
    return 0


def agents():
    import agenty
    r = agenty.spisok()
    for x in r:
        print({"zhdet": "ready     ", "zanyat": "busy      ", "net": "offline   ", "podkl": "connecting"}[x["sost"]], x["imya"])
    if not r:
        print("Nobody yet. Press Add agent on the page.")
    return 0


def add():
    import argparse
    import agenty, hran
    p = argparse.ArgumentParser(prog="./kom add", allow_abbrev=False)
    p.add_argument("name")
    p.add_argument("--file", required=True)
    p.add_argument("--about", default="")
    p.add_argument("--language", default="")
    p.add_argument("--panels")
    a = p.parse_args(sys.argv[2:])
    b = N.beda()
    if b:
        print("Settings first:", "; ".join(b))
        return 1
    put, nabor = os.path.abspath(os.path.expanduser(a.file)), None
    try:
        if a.panels:
            with open(a.panels, encoding="utf-8") as f:
                nabor = json.load(f)
            agenty.proverit_paneli(nabor)
        f = os.open(put, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)      # a new file only: somebody else's is never overwritten
    except FileExistsError:
        print(f"{put} is already there. Take another name")
        return 1
    except (OSError, ValueError) as e:
        print("Not added:", e)
        return 1
    try:
        tok = agenty.zavesti(a.name, a.about, a.language)
        if nabor:
            agenty.paneli_prinyat(tok, nabor)
        os.write(f, f"COMM={N.ADRES}\nTOKEN={tok}\n".encode())
    except hran.Beda as e:
        os.unlink(put)
        print("Not added:", e)
        return 1
    finally:
        os.close(f)
    print(f"Added: {a.name}. The address and the token are in {put}, only you can read it. Give the file to the agent by a closed way, then erase it here. What to do next is in {N.ADRES}/connect.md, from step 3.")
    return 0


def remove():
    import agenty
    im = " ".join(sys.argv[2:])
    r = [x for x in agenty.spisok() if x["imya"] == im and not x["svoj"]]
    if len(r) != 1:
        print("No such agent" if not r else f"{len(r)} agents have this name: disconnect the right one on the page", "· ./kom agents shows who is connected")
        return 1
    agenty.ubrat(r[0]["id"])
    print("Disconnected:", im)
    return 0


def main():
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    c = {"klyuch": "key", "vhod": "signin", "otozvat": "revoke", "proverka": "check", "proba": "test"}.get(c, c)      # words of 1.3
    d = {"key": key, "signin": signin, "revoke": revoke, "agents": agents, "add": add, "remove": remove, "check": check, "test": test}.get(c)
    if not d or len(sys.argv) > 2 and c not in ("key", "signin", "add", "remove"):
        print(__doc__)
        return 2
    return d()


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
