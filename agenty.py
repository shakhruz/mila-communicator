"""Agents connected over HTTPS: the one-time code, the owner's approval, the key, questions and answers.
Codes and requests live in memory only: a restart kills them, and a clock moved back does not bring them to life. On disk there is only the fingerprint of a key."""
import contextlib, hashlib, hmac, json, os, re, secrets, threading, time, unicodedata

import hran, nastrojki as N
from hran import Beda

KOD_ZHIVET = 600
OSHIBOK_V_MINUTU = 30           # wrong codes from everyone together; the right one is checked first, a stranger cannot get in its way
SNOVA = 60                      # an unconfirmed question is offered again after this many seconds
VIDY = {"golos": "voice", "pismo": "text", "knopka": "button", "razgovor": "conversation"}
LICA = {"happy": "rad", "unsure": "somn", "surprised": "udiv"}
ZNAKI = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
_z = threading.RLock()
_kod = {}                       # the only live code: {"kod","do"}
_zayavka = {}                   # the only live request
_oshibki = []
_vzglyady = {}
_vedra = {}
_zhdut = {}
CHASY = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)      # goes on while the computer sleeps, never goes back
mono = lambda: time.clock_gettime(CHASY)      # tests move it


def _hesh(t):
    return hashlib.sha256(t.encode()).hexdigest()


def _predel(kl, skolko, sekund=60):
    """Token bucket → raises 429 when it is empty."""
    with _z:
        t = mono()
        est, bylo = _vedra.get(kl, (skolko, t))
        est = min(skolko, est + (t - bylo) * skolko / sekund)
        if est < 1:
            raise Medlennee(max(1, round((1 - est) * sekund / skolko + .5)))
        _vedra[kl] = (est - 1, t)
        if len(_vedra) > 2000:
            for k in [k for k, v in _vedra.items() if t - v[1] > 600]:
                del _vedra[k]


class Medlennee(Beda):
    def __init__(self, sek):
        super().__init__(f"too many requests, wait {sek} s", "too_many_requests", 429)
        self.sek = sek


def _sob(vid, telo=None, agent=""):
    with hran.baza(True) as b:
        hran.sobytie(b, agent, vid, telo)


# ── names ──
_POHOZHI = dict(x.split(":") for x in "а:a в:b е:e к:k м:m н:h о:o р:p с:c т:t у:y х:x і:i ј:j ѕ:s ԁ:d ɡ:g ο:o α:a ε:e ρ:p υ:u ι:i κ:k ν:v τ:t".split())


def skelet(t):
    """The same for names that look alike: case, accents, Cyrillic letters that look Latin, spaces and signs do not matter."""
    t = "".join(c for c in unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", t).casefold()) if not unicodedata.combining(c))
    t = "".join(_POHOZHI.get(c, c) for c in t)
    return re.sub(r"[\W_]+", "", t.replace("0", "o").replace("1", "l").replace("|", "l"))


def _pohozhe(imya):
    s = skelet(imya)
    if any(x in s for x in map(skelet, ("system", "система", "communicator", "коммуникатор", "google", "gemini"))) or s == skelet(N.HOZYAIN):
        return imya
    return next((a["imya"] for a in spisok() if skelet(a["imya"]) == s), "")


# ── connecting ──
def novyj_kod():
    """«Add» pressed: a new code. The previous one and its request are dead."""
    with _z:
        _pogasit()
        _kod.update(kod="".join(secrets.choice(ZNAKI) for _ in range(8)), do=mono() + KOD_ZHIVET)
        return {"kod": _kod["kod"], "sek": KOD_ZHIVET}


def _pogasit():
    _kod.clear()
    if _zayavka and _zayavka["st"] == "waiting":
        _zayavka["st"] = "expired"
        _sob("zayavka")


def ubrat_kod():
    """The window was closed: an unused code dies. A request that already came stays and waits for the owner's word."""
    with _z:
        _kod.clear()


def _net_koda():
    return Beda("the code is wrong, used or expired: ask the owner for a new one", "bad_code", 410)


def poprositsya(j):
    """An agent brings a code → request with its own key. Every bad code gets the same answer."""
    imya = hran.stroka(j.get("name"), 40, "name", rezat=True, nuzhno=True)
    o_sebe = hran.stroka(j.get("about"), 160, "about", rezat=True)
    yaz = j.get("language") or ""
    if not isinstance(yaz, str) or not re.fullmatch(r"([A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,2})?", yaz):
        raise Beda("language: a code like en or pt-BR")
    kod = j.get("code")
    with _z:
        t = mono()
        zhiv = bool(_kod) and _kod["do"] > t
        if not zhiv:
            _kod.clear()
        pohozh = isinstance(kod, str) and re.fullmatch(f"[{ZNAKI}]{{8}}", kod) is not None
        if not (pohozh and zhiv and hmac.compare_digest(kod, _kod["kod"])):
            if pohozh and _zayavka and _zayavka["st"] in ("waiting", "approved", "done") and hmac.compare_digest(_hesh(kod), _zayavka["kod"]) and not _zayavka["vtoroj"]:
                _zayavka["vtoroj"] = True            # somebody else had the same code: the owner should know, before «yes» and after it
                _sob("zayavka")
            _oshibki[:] = [x for x in _oshibki if t - x < 60]
            if len(_oshibki) >= OSHIBOK_V_MINUTU:
                raise Medlennee(max(1, round(60 - (t - _oshibki[0]))))
            _oshibki.append(t)
            raise _net_koda()
        _kod.clear()
        kl = secrets.token_urlsafe(32)
        _zayavka.clear()
        _zayavka.update(id="r-" + secrets.token_hex(8), klyuch=_hesh(kl), kod=_hesh(kod), imya=imya, o_sebe=o_sebe, yazyk=yaz, st="waiting", do=t + KOD_ZHIVET, vtoroj=False, agent="",
                        znak="".join(secrets.choice(ZNAKI) for _ in range(4)))
        _sob("zayavka")
        return {"request_id": _zayavka["id"], "request_key": kl, "check": _zayavka["znak"], "status": "waiting"}


def _srok():
    if _zayavka and _zayavka["st"] in ("waiting", "approved", "done") and _zayavka["do"] < mono():
        if _zayavka["agent"]:
            _steret(_zayavka["agent"])      # approved, but the key was never used
        _zayavka["st"] = "expired"
        _sob("zayavka")


def zayavka():
    """What the owner sees."""
    with _z:
        _srok()
        if _zayavka and _zayavka["st"] in ("approved", "done") and _zayavka["vtoroj"] and not _zayavka.get("ponyal"):
            im = next((a["imya"] for a in spisok() if a["id"] == _zayavka["agent"]), None)
            return {"id": _zayavka["id"], "posle": True, "agent": _zayavka["agent"], "imya": im} if im else None
        if not _zayavka or _zayavka["st"] != "waiting":
            return None
        return {"id": _zayavka["id"], "imya": _zayavka["imya"], "o_sebe": _zayavka["o_sebe"], "yazyk": _zayavka["yazyk"], "znak": _zayavka["znak"], "vtoroj": _zayavka["vtoroj"], "pohozhe": _pohozhe(_zayavka["imya"])}


def ponyal(id_):
    """The owner has read that somebody else came with the same code."""
    with _z:
        if _zayavka and _zayavka["id"] == id_:
            _zayavka["ponyal"] = True
            _sob("zayavka")
    return {"ok": True}


def reshit(id_, da):
    with _z:
        _srok()
        if not _zayavka or not isinstance(id_, str) or _zayavka["id"] != id_ or _zayavka["st"] != "waiting":
            raise Beda("this request is over", "gone", 410)
        if da is not True:
            _zayavka["st"] = "declined"
            _sob("zayavka")
            return {"ok": True}
        aid = "a-" + secrets.token_hex(8)
        with hran.baza(True) as b:
            if b.execute("select count(*) from agenty where ubran is null").fetchone()[0] >= N.AGENTOV:
                raise Beda(f"up to {N.AGENTOV} agents", "too_many_agents", 409)
            zan = {r[0] for r in b.execute("select cvet from agenty where ubran is null")}
            b.execute("insert into agenty(id, imya, yazyk, o_sebe, klyuch, kogda, cvet) values(?,?,?,?,null,?,?)",
                      (aid, _zayavka["imya"], _zayavka["yazyk"], _zayavka["o_sebe"], time.time(), next((i for i in range(1, 9) if i not in zan), 1 + secrets.randbelow(8))))
            hran.sobytie(b, aid, "agenty")
            hran.sobytie(b, "", "zayavka")
        _zayavka.update(st="approved", agent=aid, do=mono() + KOD_ZHIVET)
        return {"ok": True, "agent": aid}


def chto_s_zayavkoj(id_, kl):
    """The agent asks how its request is. The key is given only here and only to the one who made the request. Until its first use a lost answer can be asked for again: a new key comes, the previous one dies."""
    with _z:
        _srok()
        if not _zayavka or _zayavka["id"] != id_:
            raise Beda("this request is over", "gone", 410) if _zhe_klyuch(kl) else _net_vhoda()
        if not hmac.compare_digest(_hesh(kl), _zayavka["klyuch"]):
            raise _net_vhoda()
        st = _zayavka["st"]
        if st not in ("approved", "done"):
            return {"status": st}
        tok = "mc_" + secrets.token_urlsafe(32)
        with hran.baza(True) as b:
            r = b.execute("update agenty set klyuch=? where id=? and ubran is null and videla is null", (_hesh(tok), _zayavka["agent"])).rowcount
            est_ = r or b.execute("select 1 from agenty where id=? and ubran is null", (_zayavka["agent"],)).fetchone()
        _zayavka.update(st="done")
        if not est_:                                         # approved and disconnected before the key was taken
            return {"status": "declined"}
        if not r:
            raise Beda("the token was already given and used", "gone", 410)
        return {"status": "approved", "token": tok, "agent_id": _zayavka["agent"]}


def zavesti(imya, o_sebe="", yaz=""):
    """From the command line of this very machine: an agent without the screen → its token."""
    imya, o_sebe = hran.stroka(imya, 40, "name", nuzhno=True), hran.stroka(o_sebe, 160, "about")
    if not re.fullmatch(r"([A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,2})?", yaz):
        raise Beda("language: a code like en or pt-BR")
    tok, t = "mc_" + secrets.token_urlsafe(32), time.time()
    with hran.baza(True) as b:
        est_ = b.execute("select imya, cvet from agenty where ubran is null").fetchall()
        if len(est_) >= N.AGENTOV:
            raise Beda(f"up to {N.AGENTOV} agents", "too_many_agents", 409)
        if im := _pohozhe(imya):
            raise Beda(f"{im} is already connected, and {imya} looks the same: take another name" if im != imya else f"the name {imya} is taken: by you, by the program or by a connected agent")
        aid = "a-" + secrets.token_hex(8)
        b.execute("insert into agenty(id, imya, yazyk, o_sebe, klyuch, kogda, cvet, videla) values(?,?,?,?,?,?,?,?)", (aid, imya, yaz, o_sebe, _hesh(tok), t, next((i for i in range(1, 9) if i not in [x[1] for x in est_]), 1), t - 3600))
        hran.sobytie(b, aid, "agenty")
    return tok


def _zhe_klyuch(kl):
    return len(kl) == 43


def _net_vhoda():
    return Beda("no valid token", "unauthorized", 401)


def _steret(aid):
    with hran.baza(True) as b:
        b.execute("delete from agenty where id=? and videla is null", (aid,))
        hran.sobytie(b, aid, "agenty")


def pri_zapuske():
    """Approved, but the key was never used before a restart: the request is gone, so is the empty row."""
    with hran.baza(True) as b:
        b.execute("delete from agenty where videla is null and ubran is null")


# ── who is it ──
def kto(tok, b=None):
    """Token → agent id. Nothing but the token decides who is asking."""
    if not isinstance(tok, str) or not re.fullmatch(r"mc_[\w-]{43}", tok, re.A):
        raise _net_vhoda()
    with contextlib.nullcontext(b) if b else hran.baza() as c:
        r = c.execute("select id, videla from agenty where klyuch=? and ubran is null", (_hesh(tok),)).fetchone()
        if not r:
            raise _net_vhoda()
        if r[1] is None:                                     # the first call with this key: from now on it is the only one
            c.execute("update agenty set videla=? where id=? and videla is null", (time.time(), r[0]))
            hran.sobytie(c, r[0], "agenty")
        elif time.time() - r[1] > 15:                        # any call is a sign of life: a card or a panel too, not only an answer
            c.execute("update agenty set videla=? where id=?", (time.time(), r[0]))
    return r[0]


def ya(tok):
    a = kto(tok)
    x = next(x for x in spisok() if x["id"] == a)
    return {"agent_id": a, "name": x["imya"], "language": x["yazyk"], "connected": True}


def ubrat(aid):
    """«Disconnect»: at once. The feed stays hidden for a week and then goes; a new agent with the same name does not get it."""
    if not isinstance(aid, str):
        raise Beda("no such agent", "not_found", 404)
    with _z, hran.baza(True) as b:
        r = b.execute("update agenty set klyuch=null, ubran=? where id=? and ubran is null", (time.time(), aid)).rowcount
        if not r:
            raise Beda("no such agent", "not_found", 404)
        b.execute("update voprosy set zakryt=? where agent=? and zakryt is null", (time.time(), aid))
        hran.sobytie(b, aid, "agenty")
        for k in [k for k, v in _vzglyady.items() if v["agent"] == aid]:
            _vzglyady[k]["ev"].set()
    return {"ok": True}


# ── the row ──
def _doma():
    """Is the agent on this machine waiting: wait.py touches a file while it waits. With an events channel there is nothing to look at."""
    if N.SOBYTIYA:
        return "zhdet"
    try:
        return "zhdet" if time.time() - os.stat(os.path.join(hran.VHOD, ".zhdet")).st_mtime < 45 else "net"
    except OSError:
        return "net"


def spisok():
    with hran.baza() as b:
        r = b.execute("select id, imya, yazyk, o_sebe, videla, cvet, videla is not null, lico from agenty where ubran is null order by kogda").fetchall()
        zan = {x[0] for x in b.execute("select agent from voprosy where zakryt is null and vydan is not null and vid<>'razgovor' and vydan>? group by agent", (time.time() - 900,))}
    t = time.time()
    s = [{"id": hran.DOMA, "imya": N.AGENT, "yazyk": "", "o_sebe": "", "cvet": 0, "lico": 0, "svoj": True, "sost": _doma()}] if N.AGENT else []
    return s + [{"id": i, "imya": n, "yazyk": y, "o_sebe": o, "cvet": c, "lico": lc or 0, "svoj": False, "sost": "podkl" if not kl else "net" if t - (v or 0) > 60 and i not in zan else "zanyat" if i in zan else "zhdet"} for i, n, y, o, v, c, kl, lc in r]


def est(aid):
    return isinstance(aid, str) and any(a["id"] == aid for a in spisok())


# ── three calls ──
def sleduyushchij(tok, zhdat, ack=""):
    """Wait for a question → dict or None. Two loops with one key: each question goes to one of them."""
    aid = kto(tok)
    _predel("n" + aid, 120)
    with _z:
        if _zhdut.get(aid, 0) >= 4:
            raise Medlennee(5)
        _zhdut[aid] = _zhdut.get(aid, 0) + 1
    try:
        if ack:
            with hran.baza(True) as b:
                b.execute("update voprosy set vzyat=1, zakryt=case when vid='razgovor' then ? else zakryt end where id=? and agent=? and vydan is not null", (time.time(), ack, aid))
        do, otm = mono() + zhdat, 0
        while True:
            t = time.time()
            with hran.baza() as b:
                kto(tok, b)                                  # disconnected while waiting: the wait breaks here
                usl = "agent=? and zakryt is null and vzyat=0 and (vydan is null or vydan<?) and kogda>?"
                r = b.execute(f"select 1 from voprosy where {usl} limit 1", (aid, t - SNOVA, t - hran.SUTKI)).fetchone()
                if r or t - otm > 10:
                    otm = t
                    b.execute("begin immediate")
                    b.execute("update agenty set videla=? where id=?", (t, aid))
                    v = b.execute(f"select id, vid, telo, kogda from voprosy where {usl} order by kogda limit 1", (aid, t - SNOVA, t - hran.SUTKI)).fetchone()
                    if v:
                        b.execute("update voprosy set vydan=? where id=?", (t, v[0]))
                    b.execute("commit")
                    if v:
                        return _vopros(*v)
            if mono() >= do:
                return None
            time.sleep(0.25)
    finally:
        with _z:
            _zhdut[aid] -= 1


def _vopros(id_, vid, telo, kogda):
    d = json.loads(telo)
    o = {"question_id": id_, "text": d["tekst"], "language": d.get("yazyk") or "", "by": VIDY[vid], "needs_answer": vid != "razgovor",
         "asked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(kogda)), "context": [{"who": "owner" if k == "ya" else "you", "text": x} for k, x in d.get("do_etogo") or []]}
    if vid == "knopka":
        o["pressed_on"] = {k: v for k, v in (("card_id", d.get("karta_n")), ("title", d.get("karta")), ("panel", d.get("blok"))) if v}
    if d.get("snimok"):
        o["picture"] = "/agent/v1/picture/" + d["snimok"]
    return o


def snimok(tok, im):
    """The picture from a question to this very agent; to anyone else there is no such picture."""
    aid = kto(tok)
    with hran.baza() as b:
        if not b.execute("select 1 from voprosy where agent=? and instr(telo, ?)>0", (aid, '"snimok": "%s"' % im)).fetchone():
            return None
    return hran.kartinka(im)


def otvetit(tok, j):
    aid = kto(tok)
    _predel("o" + aid, 60)
    t, id_, more, lico = hran.tekst(j.get("text"), 4000), j.get("question_id"), j.get("more", False), j.get("mood")
    if not isinstance(id_, str) or not re.fullmatch(r"q-[0-9a-f]{16}", id_):
        raise Beda("no such question", "not_found", 404)
    if type(more) is not bool:
        raise Beda("more: true or false")
    if lico is not None and (not isinstance(lico, str) or lico not in LICA):
        raise Beda("mood: " + ", ".join(LICA))
    with hran.baza(True) as b:
        kto(tok, b)
        r = b.execute("select zakryt, slov, vid from voprosy where id=? and agent=?", (id_, aid)).fetchone()
        if not r:
            raise Beda("no such question", "not_found", 404)
        if r[0] or r[2] == "razgovor":
            raise Beda("already answered", "already_answered", 409)
        if more and r[1] >= 5:
            raise Beda("up to five lines with more=true, now give the answer", "too_many_updates", 409)
        z = time.time()
        b.execute("update voprosy set vzyat=1, vydan=coalesce(vydan, ?), zakryt=?, slov=slov+1 where id=?", (z, None if more else z, id_))
        b.execute("update agenty set videla=? where id=?", (z, aid))
        hran.slovo(b, aid, "ona", t, vopros=id_, lico=LICA.get(lico), more=more)
    return {"status": "accepted", "open": more}


def karta(tok, j):
    aid = kto(tok)
    _predel("k" + aid, 20)
    d, _ = hran.karta(j.get("title"), j.get("text"), j.get("buttons") or [], j.get("link"))
    return {"card_id": hran.polozhit("karta", d, (), aid)}


def lico(tok, b):
    """The agent's own portrait: a jpg, png or webp, up to 512 KB. It is shown round. An empty body removes it."""
    aid = kto(tok)
    _predel("l" + aid, 6)
    if b and not hran.tip(b):
        raise Beda("a jpg, png or webp picture")
    hran.papki()
    p = os.path.join(hran.LICA_P, aid)
    if b:
        hran.zapis(p, b)
    elif os.path.exists(p):
        os.unlink(p)
    with hran.baza(True) as c:
        kto(tok, c)
        c.execute("update agenty set lico=? where id=?", (int(time.time() * 1000) if b else None, aid))
        hran.sobytie(c, aid, "agenty")
    return {"status": "accepted"}


def portret(aid):
    if not est(aid):
        return None
    try:
        with open(os.path.join(hran.LICA_P, aid), "rb") as f:
            b = f.read(600_000)
    except OSError:
        return None
    return (b, hran.tip(b)) if hran.tip(b) else None


# ── menu panels ──
def proverit_paneli(j):
    """→ (panels, header or None) ready to be stored, or a refusal in words."""
    p = j.get("panels") if isinstance(j, dict) else None
    if not isinstance(p, list) or len(p) > 7:
        raise Beda("panels: a list of up to 7")
    ch, ids = [], set()
    for x in p:
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", x["id"]) or x["id"] in ids:
            raise Beda("panels.id: up to 32 of a-z 0-9 _ -, all different")
        ids.add(x["id"])
        s = x.get("rows", [])
        if not isinstance(s, list) or len(s) > 30:
            raise Beda("panels.rows: a list of up to 30")
        st = []
        for r in s:
            if not isinstance(r, dict):
                raise Beda("panels.rows: {\"text\",\"note\",\"ask\"}")
            st.append({"t": hran.stroka(r.get("text"), 160, "rows.text", nuzhno=True), "z": hran.stroka(r.get("note"), 24, "rows.note"), "a": hran.stroka(r.get("ask"), 200, "rows.ask")})
        ch.append({"id": x["id"], "imya": hran.stroka(x.get("title"), 40, "panels.title", nuzhno=True), "stroki": st})
    return ch, _shapka(j["header"], ids) if j.get("header") is not None else None


def paneli_prinyat(tok, j):
    aid = kto(tok)
    _predel("p" + aid, 30)
    ch, sh = proverit_paneli(j)
    with hran.baza(True) as b:
        kto(tok, b)
        b.execute("insert or replace into paneli values(?,?,?)", (aid, json.dumps(ch, ensure_ascii=False), time.time()))
        if sh is not None:                                   # not sent: the old one stays; {} clears it
            b.execute("insert or replace into shapki values(?,?,?)", (aid, json.dumps(sh, ensure_ascii=False), time.time()))
        hran.sobytie(b, aid, "paneli")
    return {"panels": [{"id": x["id"], "position": i + 1, "hidden": x["skryt"]} for i, x in enumerate(paneli(aid))]}


def _shapka(h, ids):
    """The agent's own header next to its face: one line and up to three buttons. A button opens one of its panels or sends a phrase."""
    if not isinstance(h, dict):
        raise Beda("header: {\"line\",\"buttons\"}")
    kn, vh = [], h.get("buttons") or []
    if not isinstance(vh, list) or len(vh) > 3:
        raise Beda("header.buttons: a list of up to 3")
    for x in vh:
        if not isinstance(x, dict) or bool(x.get("panel")) == bool(x.get("ask")) or x.get("panel") and (not isinstance(x["panel"], str) or x["panel"] not in ids):
            raise Beda("header.buttons: {\"text\"} with either \"panel\", an id from panels, or \"ask\", a phrase")
        kn.append({"t": hran.stroka(x.get("text"), 24, "header.buttons.text", nuzhno=True), "p": x.get("panel") or "", "a": hran.stroka(x.get("ask"), 200, "header.buttons.ask")})
    ch, vc = [], h.get("clocks") or []
    if not isinstance(vc, list) or len(vc) > 3:
        raise Beda("header.clocks: a list of up to 3")
    for x in vc:
        if not isinstance(x, dict) or not isinstance(x.get("zone"), str) or not re.fullmatch(r"[A-Za-z_]{2,20}(/[A-Za-z0-9_+-]{1,30}){0,2}", x["zone"]):
            raise Beda("header.clocks: {\"text\",\"zone\"}, a zone like Asia/Tokyo")
        ch.append({"t": hran.stroka(x.get("text"), 24, "header.clocks.text", nuzhno=True), "z": x["zone"]})
    return {"stroka": hran.stroka(h.get("line"), 80, "header.line"), "knopki": kn, "chasy": ch}


def shapka(aid):
    with hran.baza() as b:
        r = b.execute("select telo from shapki where agent=?", (aid,)).fetchone()
    sh = json.loads(r[0]) if r else {"stroka": "", "knopki": [], "chasy": []}
    vidno = {x["id"] for x in paneli(aid) if not x["skryt"]}
    sh["knopki"] = [k for k in sh["knopki"] if not k["p"] or k["p"] in vidno]      # the panel is gone or hidden by the owner: no button into nowhere
    return sh


def paneli(aid):
    """Panels in the owner's order. The owner's choice outlives what the agent sends."""
    with hran.baza() as b:
        r = b.execute("select telo, kogda from paneli where agent=?", (aid,)).fetchone()
        por = {i: (m, bool(s)) for i, m, s in b.execute("select id, mesto, skryt from bloki where agent=?", (aid,))}
    p = json.loads(r[0]) if r else []
    for i, x in enumerate(p):
        x["skryt"], x["kogda"], x["_m"] = por.get(x["id"], (0, False))[1], r[1], (por[x["id"]][0] if x["id"] in por else 1000 + i)
    p.sort(key=lambda x: x["_m"])
    for x in p:
        del x["_m"]
    return p


def bloki(aid, por, skryt):
    if not est(aid) or not isinstance(por, list) or not isinstance(skryt, list) or len(por) > 60 or not all(isinstance(x, str) and len(x) <= 32 for x in por + skryt):
        raise Beda("order")
    with hran.baza(True) as b:
        b.executemany("insert or replace into bloki values(?,?,?,?)", [(aid, x, i, int(x in skryt)) for i, x in enumerate(por)])
        hran.sobytie(b, aid, "paneli")
    return {"ok": True}


def blok_nazhat(aid, id_, i, t):
    """A row pressed. The phrase must be exactly what the owner saw: panels may have changed meanwhile."""
    x = None
    if est(aid):
        x = {"imya": "header", "stroki": shapka(aid)["knopki"]} if id_ == "@header" else next((x for x in paneli(aid) if x["id"] == id_), None)
    s = x["stroki"][i] if x and type(i) is int and 0 <= i < len(x["stroki"]) else None
    if not s or not s["a"] or s["t"] != t:
        raise Beda("this row has changed", "changed", 409)
    with hran.baza(True) as b:
        v = hran.sprosit(aid, "knopka", s["a"], dop={"blok": x["imya"], "karta": s["t"]}, b=b)
        hran.slovo(b, aid, "ya", s["a"], vopros=v)
    return {"id": v, "tekst": s["a"]}


# ── a look at the screen: every time the owner's press ──
def vzglyanut(tok, zhdat=25):
    aid = kto(tok)
    _predel("v" + aid, 6)
    with _z:
        if any(v["agent"] == aid for v in _vzglyady.values()):
            raise Beda("you are already asking", "already_asking", 409)
        id_ = "s-" + secrets.token_hex(8)
        v = _vzglyady[id_] = {"agent": aid, "ev": threading.Event(), "ekran": None}
    try:
        _sob("vzglyad", {"id": id_}, aid)
        v["ev"].wait(zhdat)
        kto(tok)
        with _z:
            if v["ekran"] is None:
                raise Beda("the owner has not allowed this look", "not_allowed", 403)
            return {"screen": v["ekran"]}
    finally:
        with _z:
            _vzglyady.pop(id_, None)
        _sob("vzglyad_konec", {"id": id_}, aid)


def vzglyady():
    with _z:
        return [{"id": k, "agent": v["agent"]} for k, v in _vzglyady.items() if not v["ev"].is_set()]


def pokazat(id_, da, ekran):
    with _z:
        v = _vzglyady.get(id_) if isinstance(id_, str) else None
        if not v or v["ev"].is_set():
            raise Beda("this request is over", "gone", 410)
        if da is True:
            if not isinstance(ekran, dict):
                raise Beda("screen")
            aid = v["agent"]
            p = next((x for x in paneli(aid) if x["id"] == ekran.get("blok")), None)
            # built here from this agent's own rows: the page only says what is open
            v["ekran"] = {"open": ekran.get("otkryto") if ekran.get("otkryto") in ("talk", "menu", "panel") else "talk", "talking_to_you": ekran.get("agent") == aid,
                          "panel": {"id": p["id"], "title": p["imya"]} if p and ekran.get("agent") == aid else None,
                          "last_lines": [{"who": "owner" if x["kto"] == "ya" else "you", "text": x["tekst"][:600]} for x in hran.lenta(aid) if "kto" in x][-10:],
                          "cards": [{"card_id": x["karta"], "title": x["telo"].get("zag") or "", "text": x["telo"].get("podpis") or "", "pressed": x["telo"]["knopki"][x["nazhata"]] if (x["nazhata"] or 0) >= 0 and x["nazhata"] is not None else None} for x in hran.lenta(aid) if "karta" in x][-5:]}
        v["ev"].set()
    return {"ok": True}
