"""Коммуникатор: настройки. Settings of Mila Communicator: the file .env next to the program, lines NAME=value. An environment variable beats the file. The Gemini key is never kept here."""
import os, re

PAPKA = os.path.dirname(os.path.abspath(__file__))
_hoz = os.stat(PAPKA).st_uid
if _hoz != os.getuid():      # the service cannot read another user's files
    raise SystemExit(f"The Communicator belongs to another user (uid {_hoz}). Run this as that user: sudo -u '#{_hoz}' …")


def _fajl():
    d = {}
    try:
        with open(os.environ.get("KOM_ENV") or os.path.join(PAPKA, ".env"), encoding="utf-8") as f:
            for s in f:
                m = re.match(r"^\s*([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$", s)
                if m:
                    d[m[1]] = m[2].strip("\"'")
    except FileNotFoundError:
        pass
    return d


_F = _fajl()
# names in .env are English; names from 1.3 still work
PO_ANGL = {"KOM_DOMEN": "COMM_DOMAIN", "KOM_DOMEN_KLYUCHA": "COMM_PASSKEY_DOMAIN", "KOM_PORT": "COMM_PORT", "KOM_AGENT": "COMM_LOCAL_AGENT", "KOM_HOZYAIN": "COMM_OWNER", "KOM_DANNYE": "COMM_DATA",
           "KOM_KLYUCH_FAJL": "COMM_GEMINI_KEY_FILE", "KOM_MODEL": "COMM_MODEL", "KOM_GOLOS": "COMM_VOICE", "KOM_YAZYKI": "COMM_SPEECH_LANGUAGES", "KOM_PAUZA_MS": "COMM_PAUSE_MS", "KOM_ZHDAT_S": "COMM_WAIT_S",
           "KOM_VHOD_CHASOV": "COMM_SIGNIN_HOURS", "KOM_SOBYTIYA": "COMM_EVENTS_FILE", "KOM_CHAT": "COMM_CHAT", "KOM_SLUZHBA": "COMM_SERVICE", "KOM_HRANIT": "COMM_KEEP_DAYS", "KOM_AGENTOV": "COMM_MAX_AGENTS", "KOM_OBNOVLENIYA": "COMM_UPDATE_CHECK", "KOM_OBNOVLENIYA_ADRES": "COMM_UPDATE_URL"}


def n(imya, inache=""):
    a = PO_ANGL.get(imya)
    return (a and (os.environ.get(a) or _F.get(a)) or os.environ.get(imya) or _F.get(imya) or inache).strip()


def chislo(imya, inache, ot, do):
    try:
        return max(ot, min(do, int(n(imya, str(inache)))))
    except ValueError:
        return inache


DOMEN = n("KOM_DOMEN").lower()
DOMEN_KLYUCHA = n("KOM_DOMEN_KLYUCHA").lower() or DOMEN      # RP ID: the domain a passkey is tied to
PORT = chislo("KOM_PORT", 8787, 1024, 65535)
AGENT = n("KOM_AGENT")[:40]                                  # the agent on this machine, through the folder; empty: only agents connected over HTTPS
HOZYAIN = n("KOM_HOZYAIN", "Owner")[:40]
DANNYE = os.path.abspath(os.path.expanduser(n("KOM_DANNYE", os.path.join(PAPKA, "dannye"))))
KLYUCH = os.path.expanduser(n("KOM_KLYUCH_FAJL", os.path.join(DANNYE, "gemini.key")))
MODEL = n("KOM_MODEL", "models/gemini-4-live")
GOLOS = n("KOM_GOLOS")                                       # one voice for everybody; empty: by the language of the page, see GOLOSA
GOLOSA = {"en": ("Kore", "en-US"), "ru": ("ru-ru-podcaster-1", "ru"), "uz": ("Kore", "uz"), "es": ("Kore", "es"), "de": ("Kore", "de"), "zh": ("Kore", "zh-Hans")}      # page language: voice, language of speech
YAZYKI = [x.strip() for x in n("KOM_YAZYKI").split(",") if x.strip()]
PAUZA_MS = chislo("KOM_PAUZA_MS", 1600, 300, 5000)
ZHDAT_S = chislo("KOM_ZHDAT_S", 25, 3, 50)
VHOD_CHASOV = chislo("KOM_VHOD_CHASOV", 12, 1, 72)
HRANIT = chislo("KOM_HRANIT", 30, 1, 3650)                   # days the feed is kept
AGENTOV = chislo("KOM_AGENTOV", 12, 1, 50)
SOBYTIYA = os.path.expanduser(n("KOM_SOBYTIYA"))
CHAT = n("KOM_CHAT")
SLUZHBA = n("KOM_SLUZHBA", "communicator")
OBNOVLENIYA = n("KOM_OBNOVLENIYA", "yes").lower() not in ("no", "net", "0", "false")
OBNOVLENIYA_ADRES = n("KOM_OBNOVLENIYA_ADRES", "https://raw.githubusercontent.com/shakhruz/mila-communicator/main/VERSION")
NADPISI = ("en", "ru", "uz", "es", "de", "zh")               # one file per language: static/lang/<code>.json
LOKALNO = DOMEN == "localhost"
ADRES = f"http://localhost:{PORT}" if LOKALNO else f"https://{DOMEN}"
HOST = f"localhost:{PORT}" if LOKALNO else DOMEN
try:
    with open(os.path.join(PAPKA, "VERSION"), encoding="utf-8") as _f:
        VERSIYA = _f.read(40).strip()
except OSError:
    VERSIYA = "0"


def beda():
    """What is wrong with the settings, in words. Empty: all is well."""
    b = []
    if not LOKALNO and not re.fullmatch(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", DOMEN):
        b.append("COMM_DOMAIN: a domain without https:// and slashes, for example talk.example.com; or localhost to try it on this computer")
    if DOMEN_KLYUCHA != DOMEN and not ("." in DOMEN_KLYUCHA.strip(".") and DOMEN.endswith("." + DOMEN_KLYUCHA)):
        b.append("COMM_PASSKEY_DOMAIN: empty, or a domain that COMM_DOMAIN is inside of (example.com for talk.example.com)")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,40}", SLUZHBA):
        b.append("COMM_SERVICE: small Latin letters, digits and hyphens")
    if not re.fullmatch(r"models/[A-Za-z0-9._-]{1,80}", MODEL):
        b.append("COMM_MODEL: looks like models/name")
    if not re.fullmatch(r"[A-Za-z0-9_-]{0,60}", GOLOS):
        b.append("COMM_VOICE: one word in Latin letters, or empty")
    if OBNOVLENIYA and not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?/[\x21-\x7e]*", OBNOVLENIYA_ADRES):
        b.append("COMM_UPDATE_URL: a full https:// address of the VERSION file, or COMM_UPDATE_CHECK=no")
    if SOBYTIYA and not (os.path.isabs(SOBYTIYA) and CHAT):
        b.append("COMM_EVENTS_FILE: a full path, together with COMM_CHAT")
    return b
