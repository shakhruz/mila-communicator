"""Storage shared by the server and say.py: one SQLite file. Agents, questions, answers, the feed, cards, menu panels, and one stream of events for the page.
The agent that lives on this machine (id "home") still gets its questions as files in vhodyashchie/. Agents connected over HTTPS get theirs from the table voprosy."""
import contextlib, json, os, re, secrets, sqlite3, stat, threading, time, unicodedata, urllib.parse

import nastrojki as N

BAZA = os.path.join(N.DANNYE, "kom.db")
VHOD = os.path.join(N.DANNYE, "vhodyashchie")
KART = os.path.join(N.DANNYE, "kartinki")
LICA_P = os.path.join(N.DANNYE, "lica")
DOMA = "home"
NOMER = re.compile(r"[vq]-[0-9a-f]{16}")
IMYA_K = re.compile(r"[0-9a-f]{32}")
LICA = ("rad", "somn", "udiv")
MAX_K = 8 * 1024 * 1024
SUTKI = 86400
_gotova, _zam = set(), threading.Lock()


class Beda(ValueError):
    """Refusal with a stable code for programs and words for people."""
    def __init__(self, slova, kod="bad_field", http=400):
        super().__init__(slova)
        self.kod, self.http = kod, http


def papki():
    for p in (N.DANNYE, VHOD, KART, LICA_P):
        os.makedirs(p, mode=0o700, exist_ok=True)
        os.chmod(p, 0o700)


TABLICY = """
create table if not exists otvety(id text primary key, tekst text, lico text, kogda real);
create table if not exists ekran(n integer primary key autoincrement, vid text, telo text, kogda real, pokazano real, nazhata integer);
create table if not exists agenty(id text primary key, imya text, yazyk text, o_sebe text, klyuch text unique, kogda real, videla real, cvet integer, ubran real, lico integer);
create table if not exists voprosy(id text primary key, agent text, vid text, telo text, kogda real, vydan real, vzyat integer default 0, zakryt real, slov integer default 0);
create index if not exists voprosy_a on voprosy(agent, zakryt, kogda);
create table if not exists lenta(n integer primary key autoincrement, agent text, kto text, tekst text, kogda real, snimok text);
create index if not exists lenta_a on lenta(agent, n);
create table if not exists sob(n integer primary key autoincrement, agent text, vid text, telo text, kogda real);
create table if not exists paneli(agent text primary key, telo text, kogda real);
create table if not exists shapki(agent text primary key, telo text, kogda real);
create table if not exists nastr(k text primary key, v text);
create table if not exists bloki(agent text, id text, mesto integer, skryt integer, primary key(agent, id));
"""


def _sozdat(b):
    b.executescript(TABLICY)
    if "agent" not in [r[1] for r in b.execute("pragma table_info(ekran)")]:      # base made by 1.3: its cards belong to the home agent
        try:
            b.execute(f"alter table ekran add column agent text default '{DOMA}'")
        except sqlite3.OperationalError:                                          # another process was first
            if "agent" not in [r[1] for r in b.execute("pragma table_info(ekran)")]:
                raise


@contextlib.contextmanager
def baza(pishem=False):
    """pishem=True: one transaction, all or nothing."""
    if BAZA not in _gotova or not os.path.exists(BAZA):
        with _zam:
            papki()
            os.close(os.open(BAZA, os.O_RDWR | os.O_CREAT, 0o600))
            b = sqlite3.connect(BAZA, timeout=10, isolation_level=None)
            try:
                b.execute("pragma journal_mode=wal")
                _sozdat(b)
            finally:
                b.close()
            _gotova.add(BAZA)
    b = sqlite3.connect(BAZA, timeout=10, isolation_level=None)
    try:
        if pishem:
            b.execute("begin immediate")
        yield b
        if pishem:
            b.execute("commit")
    except BaseException:
        if b.in_transaction:
            b.execute("rollback")
        raise
    finally:
        b.close()


# ── words from outside ──
def stroka(t, dlina, chto, rezat=False, nuzhno=False):
    """One line of plain text: no control characters, no marks that turn text around, no invisible ones."""
    if t is None:
        t = ""
    if not isinstance(t, str):
        raise Beda(f"{chto}: must be a string")
    t = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+", " ", t)
    t = re.sub(r"[\u061c\u200b\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff\ufff9-\ufffb\ud800-\udfff]+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > dlina:
        if not rezat:
            raise Beda(f"{chto}: longer than {dlina} characters", "too_long")
        t = t[:dlina].rstrip()
    if nuzhno and not any(unicodedata.category(c)[0] in "LNSP" for c in t):
        raise Beda(f"{chto}: empty")
    return t


def tekst(t, dlina, chto="text"):
    """Several lines are fine here."""
    if not isinstance(t, str):
        raise Beda(f"{chto}: must be a string")
    t = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200b\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff\ud800-\udfff]+", "", t.replace("\r\n", "\n")).strip()
    if not t:
        raise Beda(f"{chto}: empty")
    if len(t) > dlina:
        raise Beda(f"{chto}: longer than {dlina} characters", "too_long")
    return t


# ── events and the feed ──
def sobytie(b, agent, vid, telo=None):
    return b.execute("insert into sob(agent, vid, telo, kogda) values(?,?,?,?)", (agent, vid, json.dumps(telo or {}, ensure_ascii=False), time.time())).lastrowid


def slovo(b, agent, kto, t, **dop):
    """A line in the agent's own feed, and the event that shows it on every open page."""
    b.execute("insert into lenta(agent, kto, tekst, kogda, snimok) values(?,?,?,?,?)", (agent, kto, t, time.time(), dop.get("snimok")))
    sobytie(b, agent, "slovo", {"kto": kto, "tekst": t, **dop})


def sobytiya(posle):
    with baza() as b:
        r = b.execute("select n, agent, vid, telo from sob where n>? order by n limit 200", (posle,)).fetchall()
    return [{"n": n, "agent": a, "vid": v, **json.loads(t)} for n, a, v, t in r]


def poslednee():
    with baza() as b:
        return b.execute("select coalesce(max(n), 0) from sob").fetchone()[0]


def lenta(agent, skolko=80):
    """The last lines and live cards of one agent, oldest first."""
    t = time.time()
    with baza() as b:
        s = [{"kto": k, "tekst": x, "kogda": z, "snimok": sn} for k, x, z, sn in b.execute("select kto, tekst, kogda, snimok from lenta where agent=? order by n desc limit ?", (agent, skolko))]
        k = [_karta_vid(*r) for r in b.execute("select n, telo, nazhata, kogda from ekran where vid='karta' and agent=? and kogda>? order by n desc limit 30", (agent, t - 7 * SUTKI))]
    return sorted(s + k, key=lambda x: x["kogda"])


def _karta_vid(n, telo, nazhata, kogda):
    return {"karta": n, "telo": json.loads(telo), "nazhata": -1 if nazhata is None and kogda < time.time() - SUTKI else nazhata, "kogda": kogda}      # buttons live for a day, then the card only shows


# ── questions ──
def zapis(put, dannye):
    vr = f"{put}.{secrets.token_hex(4)}.chast"
    with os.fdopen(os.open(vr, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(dannye)
    os.replace(vr, put)


def slova(d):
    """For the home agent: the question as one text, what was said and how to answer."""
    id_, say = d["id"], os.path.join(N.PAPKA, "say.py")
    nach = {"golos": "🎙 By voice", "pismo": "⌨️ Written in the Communicator", "knopka": "🔘 Button pressed", "razgovor": "🎙 The conversation ended"}[d["vid"]]
    t = f"[{nach}, id={id_}] {N.HOZYAIN}: {d['tekst']}"
    if d.get("do_etogo"):
        t += "\n\nJust before that:\n" + "\n".join(f"{N.HOZYAIN if k == 'ya' else N.AGENT}: {x}" for k, x in d["do_etogo"])
    if d["vid"] == "razgovor":
        return t + "\n\n(No answer needed. Save what matters, do what was promised.)"
    if d["vid"] == "golos":
        t += f"\n\n(The answer is spoken aloud: 1–4 short sentences in the language of the question, no lists, no links. The voice waits {N.ZHDAT_S} seconds; a later answer is spoken in the next pause."
    else:
        t += "\n\n(The answer is shown as text; if a conversation is on, it is also spoken."
    return t + f" To answer: python3 {say} {id_} <<'SAY'\ntext\nSAY\nPicture, buttons, link, video: python3 {say} --help. Letters, money and anything irreversible: only after a separate yes.)"


def sprosit(agent, vid, t, do_etogo=(), yazyk="", dop=None, b=None):
    """A question to one agent → its number. do_etogo: the last lines, only from the same agent's conversation."""
    do = [["ya" if k == "ya" else "ona", str(x)[:600]] for k, x in list(do_etogo)[-10:]]
    t = str(t).strip()[:8000 if vid == "razgovor" else 4000]
    if agent != DOMA:
        id_ = "q-" + secrets.token_hex(8)
        telo = {"tekst": t, "yazyk": yazyk, "do_etogo": do, **(dop or {})}
        with contextlib.nullcontext(b) if b else baza(True) as c:
            if not c.execute("select 1 from agenty where id=? and ubran is null and videla is not null", (agent,)).fetchone():
                raise Beda("this agent is not connected", "no_agent", 404)
            if c.execute("select count(*) from voprosy where agent=? and zakryt is null and kogda>?", (agent, time.time() - SUTKI)).fetchone()[0] >= 200:
                raise Beda("too many questions are waiting for this agent", "busy", 429)
            c.execute("insert into voprosy(id, agent, vid, telo, kogda) values(?,?,?,?,?)", (id_, agent, vid, json.dumps(telo, ensure_ascii=False), time.time()))
        return id_
    if not N.AGENT:
        raise Beda("this agent is not connected", "no_agent", 404)
    papki()
    id_ = "v-" + secrets.token_hex(8)
    if vid == "knopka" and dop and dop.get("karta"):
        t = f"«{t}» under the card «{dop['karta']}»"
    if dop and dop.get("snimok"):
        t += "\n(Picture from the owner: " + os.path.join(KART, dop["snimok"]) + ")"
    d = {"id": id_, "vid": vid, "kogda": int(time.time()), "tekst": t, "do_etogo": do}
    d["slova"] = slova(d)
    if N.SOBYTIYA:                                                # the agent already has a Claude Code events channel: one line there instead of a file
        ev = {"ts": int(time.time() * 1000), "method": "notifications/claude/channel", "params": {"content": d["slova"], "meta": {
            "chat_id": N.CHAT, "message_id": id_, "user": "owner", "user_id": N.CHAT, "chat_type": "private", "from": "owner", "source": "kommunikator",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}}}
        fd = os.open(N.SOBYTIYA, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, (json.dumps(ev, ensure_ascii=False) + "\n").encode())
        finally:
            os.close(fd)
    else:
        zapis(os.path.join(VHOD, f"{int(time.time() * 1000):013d}-{id_}.json"), json.dumps(d, ensure_ascii=False, indent=1).encode())
    return id_


# ── answers of the home agent ──
def otvetit(id_, t, lico=None, more=False):
    if not re.fullmatch(r"v-[0-9a-f]{16}", id_ or ""):
        raise Beda("question id looks like v-…, it is in the question itself")
    if lico and lico not in LICA:
        raise Beda("face: " + ", ".join(LICA))
    t = tekst(t, 4000)
    with baza(True) as b:
        if not more:
            b.execute("insert or replace into otvety(id, tekst, lico, kogda) values(?,?,?,?)", (id_, t, lico, time.time()))
        slovo(b, DOMA, "ona", t, vopros=id_, lico=lico, more=more)
        zhiva()


def zhiva():
    """The home agent has just said something: it is here, though it is not waiting for a question at this second."""
    try:
        with open(os.path.join(VHOD, ".zhdet"), "w"):
            pass
        os.utime(os.path.join(VHOD, ".zhdet"))
    except OSError:
        pass


def otvet(id_):
    with baza() as b:
        r = b.execute("select tekst, lico from otvety where id=?", (id_,)).fetchone()
    return {"tekst": r[0], "lico": r[1]} if r else None


# ── cards ──
def tip(b):
    return "image/jpeg" if b[:3] == b"\xff\xd8\xff" else "image/png" if b[:8] == b"\x89PNG\r\n\x1a\n" else "image/webp" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else None


def _kartinka(put):
    try:
        with open(os.path.expanduser(put), "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise Beda("picture: not a file")
            b = f.read(MAX_K + 1)
    except OSError:
        raise Beda("picture: the file did not open")
    if len(b) > MAX_K or not tip(b):
        raise Beda("picture: jpg, png or webp up to 8 MB")
    return b


def ssylka(imya, url):
    imya = stroka(imya, 60, "link.text")
    if not isinstance(url, str):
        raise Beda("link.url: must be a string")
    url = url.strip()
    try:
        u = urllib.parse.urlsplit(url)
        horosho = u.scheme == "https" and u.hostname and "." in u.hostname and "@" not in u.netloc and url.isascii()
    except ValueError:
        horosho = False
    if not horosho or len(url) > 2000 or re.search(r"[\s\x00-\x1f\\\"<>]", url):
        raise Beda("link.url: only a full https:// address")
    return {"imya": imya or u.hostname, "url": url, "domen": u.hostname}


def youtube(t):
    m = re.search(r"(?:youtu\.be/|[?&]v=|/shorts/|/embed/|/live/|^)([A-Za-z0-9_-]{11})(?:[?&#/]|$)", str(t or "").strip())
    if not m:
        raise Beda("youtube: the address of a video or its 11-character id")
    return m[1]


def karta(zag="", podpis="", knopki=(), ss=None, kartinki=()):
    """Everything is checked first and written later: a mistake never leaves half a card."""
    if not isinstance(knopki, (list, tuple)) or len(knopki) > 4:
        raise Beda("buttons: a list of up to 4")
    kn = [stroka(x, 24, "button", nuzhno=True) for x in knopki]
    if len(set(kn)) != len(kn):
        raise Beda("buttons: must all be different")
    if ss is not None and not isinstance(ss, dict):
        raise Beda("link: {\"text\",\"url\"}")
    if len(kartinki) > 3:
        raise Beda("pictures: up to 3")
    d = {"zag": stroka(zag, 80, "title"), "podpis": stroka(podpis, 400, "text"), "knopki": kn, "ssylka": ssylka(ss.get("text"), ss.get("url")) if ss else None}
    kb = [_kartinka(p) for p in kartinki]
    if not kb and not any(d.values()):
        raise Beda("the card is empty")
    if (kn or d["ssylka"]) and not (d["podpis"] or d["zag"]):
        raise Beda("buttons and links need a title or a text")
    return d, kb


def polozhit(vid, telo, kb=(), agent=DOMA):
    papki()
    telo = dict(telo)
    if vid == "karta":
        telo["kartinki"] = []
        for x in kb:
            telo["kartinki"].append(secrets.token_hex(16))
            zapis(os.path.join(KART, telo["kartinki"][-1]), x)
    if agent == DOMA:
        zhiva()                                             # before the event: the page asks for the colour in the same answer
    with baza(True) as b:
        n = b.execute("insert into ekran(vid, telo, kogda, agent) values(?,?,?,?)", (vid, json.dumps(telo, ensure_ascii=False), time.time(), agent)).lastrowid if vid == "karta" else 0
        sobytie(b, agent, vid, {"karta": n, "telo": telo, "nazhata": None} if n else telo)
    return n


def nazhat(n, i):
    """A button works once → (agent, question number, words) or None."""
    with baza(True) as b:
        r = b.execute("select telo, agent from ekran where n=? and vid='karta' and nazhata is null and kogda>?", (n, time.time() - SUTKI)).fetchone()
        t = json.loads(r[0]) if r else {}
        kn = t.get("knopki") or []
        if not 0 <= i < len(kn):
            return None
        kto, chto = r[1] or DOMA, t.get("zag") or t.get("podpis") or ""
        id_ = sprosit(kto, "knopka", kn[i], dop={"karta": chto, "karta_n": n}, b=b)
        b.execute("update ekran set nazhata=? where n=?", (i, n))
        slovo(b, kto, "ya", kn[i], vopros=id_)
        sobytie(b, kto, "nazhata", {"karta": n, "i": i})
        return kto, id_, kn[i]


def kartinka(imya):
    if not IMYA_K.fullmatch(imya):
        return None
    try:
        with open(os.path.join(KART, imya), "rb") as f:
            b = f.read(MAX_K + 1)
    except OSError:
        return None
    return (b, tip(b)) if tip(b) else None


def snimok_prinyat(b):
    """A picture from the owner for one agent → its number."""
    if not tip(b):
        raise Beda("picture: jpg, png or webp")
    papki()
    im = secrets.token_hex(16)
    zapis(os.path.join(KART, im), b)
    return im


# ── the guided start ──
SHAGI = ("golos", "perebit", "delo", "menyu", "snimok", "reshenie")


def tur():
    with baza() as b:
        r = b.execute("select v from nastr where k='tur'").fetchone()
    return json.loads(r[0]) if r else {"gotovo": [], "skryt": False}


def tur_shag(j):
    """A step is done, or the owner put the tour away or brought it back."""
    if j.get("shag") not in SHAGI and not isinstance(j.get("skryt"), bool):
        raise Beda("tour")
    with baza(True) as b:
        r = b.execute("select v from nastr where k='tur'").fetchone()
        t = json.loads(r[0]) if r else {"gotovo": [], "skryt": False}
        if isinstance(j.get("skryt"), bool):
            t["skryt"] = j["skryt"]
        elif j["shag"] not in t["gotovo"]:
            t["gotovo"].append(j["shag"])
        b.execute("insert or replace into nastr values('tur', ?)", (json.dumps(t),))
        sobytie(b, "", "tur", t)
    return t


def uborka():
    t, ned = time.time(), time.time() - 7 * SUTKI
    with baza(True) as b:
        b.execute("delete from otvety where kogda<?", (ned,))
        b.execute("delete from ekran where kogda<?", (ned,))
        b.execute("delete from voprosy where kogda<?", (ned,))
        b.execute("delete from sob where kogda<? and n<(select max(n) from sob)", (t - SUTKI,))      # the last one stays: numbers must not start again
        b.execute("delete from lenta where kogda<?", (t - N.HRANIT * SUTKI,))
        for a, in b.execute("select id from agenty where ubran<?", (ned,)).fetchall():
            for tb, st in (("lenta", "agent"), ("ekran", "agent"), ("voprosy", "agent"), ("paneli", "agent"), ("shapki", "agent"), ("bloki", "agent"), ("agenty", "id")):
                b.execute(f"delete from {tb} where {st}=?", (a,))
            with contextlib.suppress(OSError):
                os.unlink(os.path.join(LICA_P, a))
    for p, srok in ((KART, 7 * SUTKI), (VHOD, 7 * SUTKI)):
        for f in list(os.scandir(p)):
            try:
                if f.is_file(follow_symlinks=False) and f.stat(follow_symlinks=False).st_mtime < t - srok:
                    os.unlink(f.path)
            except OSError:
                pass
