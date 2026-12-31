#!/usr/bin/env python3
"""say.py: the answer of the agent that lives on this machine, and what it shows. Agents connected over HTTPS do not need this file, see skills/connect-agent/SKILL.md.

Answer a question (its number is in the question), the text goes to stdin:
  python3 say.py v-0123456789abcdef <<'SAY'
  The meeting is at three, everything is ready.
  SAY
  --mood happy | unsure | surprised    the face while the answer sounds
  --more                               "working on it": the question stays open

A card, with an answer or on its own (then without a number):
  --title "<text>"             up to 80 characters
  --text "<text>"              up to 400 characters
  --buttons "Yes|Later"        up to 4, 24 characters each; a press comes to you as a new question
  --link "Name|https://…"
  --picture <file>             jpg, png or webp up to 8 MB; up to three times
  --youtube <address or id>    a video on the screen"""
import argparse, sys

import hran

PREZHNIE = {"rad": "rad", "somn": "somn", "udiv": "udiv"}      # words of 1.3
MOOD = {"happy": "rad", "unsure": "somn", "surprised": "udiv"}


def main():
    if "--help" in sys.argv or "--pomoshch" in sys.argv or len(sys.argv) == 1:
        print(__doc__)
        return 0
    p = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    p.add_argument("nomer", nargs="?")
    p.add_argument("--mood", "--lico", choices=[*MOOD, *PREZHNIE])
    p.add_argument("--more", action="store_true")
    p.add_argument("--picture", "--kartinka", action="append", default=[])
    p.add_argument("--title", default="")
    p.add_argument("--text", "--podpis", default="")
    p.add_argument("--buttons", "--knopki", default="")
    p.add_argument("--link", "--ssylka", default="")
    p.add_argument("--youtube", default="")
    a = p.parse_args()
    try:
        ss = None
        if a.link:
            im, cherta, url = a.link.rpartition("|")
            ss = {"text": im if cherta else "", "url": url}
        est = bool(a.picture or a.title or a.text or a.buttons or ss)
        k = hran.karta(a.title, a.text, [x.strip() for x in a.buttons.split("|")] if a.buttons else (), ss, a.picture) if est else None      # everything is checked first, then sent
        yt = hran.youtube(a.youtube) if a.youtube else None
        t = sys.stdin.read().strip() if a.nomer else ""
        if a.nomer and (not a.nomer.startswith("v-") or not hran.NOMER.fullmatch(a.nomer) or not t):
            raise hran.Beda("a question number like v-… and the text through stdin are needed")
        if not (a.nomer or est or yt):
            raise hran.Beda("nothing to show")
        if a.nomer:
            hran.tekst(t, 4000)
        if k:
            hran.polozhit("karta", *k)
        if yt:
            hran.polozhit("youtube", {"id": yt})
        if a.nomer:
            hran.otvetit(a.nomer, t, MOOD.get(a.mood, a.mood), a.more)
    except hran.Beda as e:
        print("not sent:", e, file=sys.stderr)
        return 2
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
