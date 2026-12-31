#!/usr/bin/env python3
"""Mila Communicator: talk to your agents by voice. Listens on 127.0.0.1 only; to the outside through your own https (Caddy, nginx, a tunnel).
Two separate doors. The owner's page: a passkey, then a cookie, commands only from our own page. Agents: /agent/v1/, only a token in a header; the cookie means nothing there, and the token means nothing anywhere else.
The page talks to Gemini through us with a one-time pass: the Gemini key never leaves the server."""
import datetime, errno, http.client, json, os, re, secrets, socket, ssl, threading, time, urllib.parse, urllib.request
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import agenty, hran, nastrojki as N, vhod

STATIC = os.path.join(N.PAPKA, "static")
JS, CSS = "text/javascript; charset=utf-8", "text/css; charset=utf-8"
OTKRYTO = {"/": ("index.html", "text/html; charset=utf-8"), "/kom.css": ("kom.css", CSS), "/kom.js": ("kom.js", JS), "/menu.js": ("menu.js", JS), "/mik.js": ("mik.js", JS), "/manifest.json": ("manifest.json", "application/manifest+json"),
           **{f"/icon-{n}.png": (f"icon-{n}.png", "image/png") for n in (180, 192, 512)}}
OTKRYTO.update({f"/lang/{x}.json": (f"lang/{x}.json", "application/json; charset=utf-8") for x in N.NADPISI})
GEMINI = os.environ.get("KOM_GEMINI_PROBA", "")      # tests only: 127.0.0.1:port of a stand-in for Gemini
if GEMINI and not re.fullmatch(r"127\.0\.0\.1:\d{2,5}", GEMINI):
    raise SystemExit("KOM_GEMINI_PROBA: 127.0.0.1:port only")
G_HOST = "generativelanguage.googleapis.com"
WS_PUT = "/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContentConstrained"
_zamok, _propuska, _kanaly = threading.Lock(), {}, [0]

CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; media-src 'self' blob:; manifest-src 'self'; worker-src 'self'; "
       f"connect-src 'self' {N.ADRES.replace('http', 'ws', 1)}; frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
PRAVA = "microphone=(self), camera=(), display-capture=(), geolocation=()"


SLOVA_PUTI = set("agent v1 connect next answer card panels look me api vse sob paneli kartinka kanal vhod novyj-nachalo novyj-konec nachalo konec vyjti agenty kod kod-ubrat reshit ponyal ubrat vzglyad nazhat pozyvnoj sprosit slovo razgovor blok bloki health lang kom.js menu.js kom.css mik.js lico face connect.md picture snimok tur".split())


def zhurnal(*a):
    """No words of the conversation, no names, no codes: only what happened."""
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def _soedinenie():
    return http.client.HTTPConnection(GEMINI, timeout=30) if GEMINI else http.client.HTTPSConnection(G_HOST, timeout=30, context=ssl.create_default_context())


def gemini(metod, put, telo=None):
    with open(N.KLYUCH, encoding="utf-8") as f:
        kl = f.read().strip()
    c = _soedinenie()
    try:
        c.request(metod, put, json.dumps(telo).encode() if telo is not None else None, {"x-goog-api-key": kl, "Content-Type": "application/json"})
        o = c.getresponse()
        b = o.read(4_000_000)
    finally:
        c.close()
    if o.status != 200:
        raise RuntimeError(f"Gemini answered {o.status}")
    return json.loads(b)


INSTRUMENTY = [{"functionDeclarations": [
    {"name": "sprosit_golovu", "description": "Подумать своей головой: дела, люди, документы, решения, советы, поиск, поручения. Ответ произнеси дословно, как свой. Приходит за 3–25 секунд.",
     "parameters": {"type": "OBJECT", "properties": {"zapros": {"type": "STRING", "description": "Что сказал человек, дословно"}}, "required": ["zapros"]}},
    {"name": "ekran", "description": "Экран перед человеком. Только по прямой просьбе. menyu — открыть меню; razdel — открыть раздел меню, в imya его название словами человека; zakryt — вернуться к разговору; shiroko и uzko — раскрыть открытый раздел на весь экран и вернуть; agent — позвать другого помощника, в imya его имя словами человека.",
     "parameters": {"type": "OBJECT", "properties": {"chto": {"type": "STRING", "enum": ["menyu", "razdel", "zakryt", "shiroko", "uzko", "agent", "ubrat_video", "krupno", "melko"]}, "imya": {"type": "STRING"}}, "required": ["chto"]}}]}]
YAZYK_GOLOSA = {"ru": "русский", "en": "английский", "uz": "узбекский", "es": "испанский", "de": "немецкий", "zh": "китайский"}


def pozyvnoj(imya, yaz):
    """A one-time pass to Gemini: the role, the voice and the tools are sealed into it, the page cannot change them."""
    with open(os.path.join(N.PAPKA, "rol.txt"), encoding="utf-8") as f:
        rol = f.read()
    rol = rol.replace("{agent}", imya).replace("{hozyain}", N.HOZYAIN).replace("{yazyk}", YAZYK_GOLOSA.get(yaz, "английский"))
    try:
        with open(os.path.join(N.DANNYE, "svedeniya.txt"), encoding="utf-8") as f:
            rol += "\n\nСведения:\n" + f.read(20000).strip()
    except FileNotFoundError:
        pass
    rol += "\n\nСейчас: " + time.strftime("%d.%m.%Y %H:%M")
    t = datetime.datetime.now(datetime.timezone.utc)
    do = lambda m: (t + datetime.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ")
    golos, rech = N.GOLOSA.get(yaz, N.GOLOSA["en"])      # without a language Gemini speaks every one with an American accent
    nastr = {"model": N.MODEL, "systemInstruction": {"parts": [{"text": rol}]},
             "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": N.GOLOS or golos}}, "languageCode": rech}},
             "realtimeInputConfig": {"automaticActivityDetection": {"endOfSpeechSensitivity": "END_SENSITIVITY_LOW", "silenceDurationMs": N.PAUZA_MS}},
             "inputAudioTranscription": {"languageCodes": N.YAZYKI} if N.YAZYKI else {}, "outputAudioTranscription": {},
             "contextWindowCompression": {"slidingWindow": {}}, "tools": INSTRUMENTY}
    return gemini("POST", "/v1beta/auth_tokens", {"uses": 1, "expireTime": do(30), "newSessionExpireTime": do(2), "bidiGenerateContentSetup": nastr})["name"]


class Zapros(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "communicator"
    sys_version = ""
    timeout = 15             # a request that started and never finished holds a thread no longer; an idle connection between requests lives longer than the proxy's
    byl = False

    def handle_one_request(self):
        self.connection.settimeout(100 if self.byl else self.timeout)
        super().handle_one_request()
        self.byl = True

    def parse_request(self):
        self.connection.settimeout(self.timeout)
        return super().parse_request()

    def log_message(self, *a):
        pass

    def otdat(self, kod, telo=b"", tip="application/json; charset=utf-8", csp=CSP, kuka=None, zag=()):
        if isinstance(telo, (dict, list)):
            telo = json.dumps(telo, ensure_ascii=False).encode()
        self.connection.settimeout(120)
        if getattr(self, "ne_prochitano", 0):                # answered without reading the body: nothing more may come through this connection
            self.close_connection = True
        self.send_response(kod)
        for k, v in (("Content-Type", tip), ("Content-Length", str(len(telo))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Content-Security-Policy", csp),
                     ("Referrer-Policy", "strict-origin-when-cross-origin"), ("Permissions-Policy", PRAVA), ("Cross-Origin-Opener-Policy", "same-origin"), *zag):
            if not (kod == 204 and k.startswith("Content-")):
                self.send_header(k, v)
        if not N.LOKALNO:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        if kuka is not None:
            self.send_header("Set-Cookie", f"{vhod.KUKA}={kuka}; Path=/; HttpOnly; SameSite=Strict; Max-Age={vhod.SROK if kuka else 0}" + ("" if N.LOKALNO else "; Secure"))
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if kod != 204 and self.command != "HEAD":
            self.wfile.write(telo)

    def sessiya(self):
        try:
            k = SimpleCookie(self.headers.get("Cookie", "")).get(vhod.KUKA)
        except CookieError:
            return ""
        return k.value if k and vhod.nasha(k.value) else ""

    def telo(self, predel=60000):
        """Body → dict. We do not read what is over the limit."""
        n = self.ne_prochitano
        if n > predel:
            raise hran.Beda(f"the body is over {predel // 1000} KB", "too_large", 413)
        try:
            j = json.loads(self.syroe() or b"{}")
        except (ValueError, RecursionError):
            raise hran.Beda("the body is not JSON", "bad_json")
        if not isinstance(j, dict):
            raise hran.Beda("the body must be a JSON object", "bad_json")
        return j

    def syroe(self):
        """The whole body as bytes. The caller has checked the size."""
        b = self.rfile.read(self.ne_prochitano)
        if len(b) != self.ne_prochitano:
            raise ConnectionError
        self.ne_prochitano = 0
        return b

    def do_GET(self):
        self.vesti(self.get)

    do_HEAD = do_GET

    def do_POST(self):
        self.vesti(self.post)

    def do_PUT(self):
        self.vesti(self.post)

    do_DELETE = do_PUT

    def vesti(self, delo):
        self.put, _, self.hvost = self.path.partition("?")
        if self.headers.get("Host", "").lower() != N.HOST and self.put != "/health":      # somebody else's name in front of our address
            self.ne_prochitano, self.close_connection = 0, True
            return self.otdat(421, {"error": "wrong_host", "message": "open the address from COMM_DOMAIN"})
        # Where this request ends must be beyond doubt: an unread body would become the next request on the same connection, and behind a proxy that is somebody else's, with the owner's cookie
        dl = self.headers.get_all("Content-Length") or ["0"]
        self.ne_prochitano = 0 if len(dl) > 1 or not re.fullmatch(r"\d{1,12}", dl[0].strip(), re.A) else int(dl[0])
        slomano = self.headers.defects or self.headers.get_payload()      # the parser stopped at a bad line and may have missed Content-Length
        if slomano or self.headers.get("Transfer-Encoding") or len(dl) > 1 or not re.fullmatch(r"\d{1,12}", dl[0].strip(), re.A) or self.ne_prochitano and self.command not in ("POST", "PUT"):
            self.close_connection = True
            return self.otdat(400, {"error": "bad_body", "message": "one Content-Length, no chunks, and no body with GET, HEAD and DELETE"})
        agent = self.put.startswith("/agent/")
        try:
            (self.agent if agent else delo)()
        except hran.Beda as e:
            zhurnal("refused", self.command, self.vid(), e.http, e.kod)
            self.otdat(e.http, {"error": e.kod, "message": str(e)}, zag=[("Retry-After", str(e.sek))] if isinstance(e, agenty.Medlennee) else [("WWW-Authenticate", "Bearer")] if e.http == 401 and agent else ())
        except vhod.Otkaz as e:
            zhurnal("refused", self.command, self.vid(), 403)
            self.otdat(403, {"error": "refused", "beda": str(e), "message": "refused"})
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception as e:
            zhurnal("failure", self.command, self.vid(), type(e).__name__, str(e)[:120] if isinstance(e, RuntimeError) else "")
            self.close_connection = True
            self.otdat(502, {"error": "failure", "message": "something broke here, see the service log"})

    def vid(self):
        """The path for the log: only words we know. A key pasted into an address by mistake does not get here."""
        return "/".join(x if not x or x in SLOVA_PUTI else "…" for x in self.put.split("/")[:6])

    # ── agents' door ──
    def klyuch(self):
        m = re.fullmatch(r"Bearer ([\w-]{20,100})", self.headers.get("Authorization", ""), re.A | re.I)
        if not m:
            raise agenty._net_vhoda()
        return m[1]

    def agent(self):
        p, k = self.put, self.command
        m = re.fullmatch(r"/agent/v1/connect/(r-[0-9a-f]{16})", p)
        if (k, p) == ("POST", "/agent/v1/connect"):
            j = self.json_telo()
            r = agenty.poprositsya(j)
            zhurnal("an agent asks to connect")
            return self.otdat(202, r)
        if k == "GET" and m:
            r = agenty.chto_s_zayavkoj(m[1], self.klyuch())
            if "token" in r:
                zhurnal("an agent is connected")
            return self.otdat(200, r)
        if (k, p) == ("GET", "/agent/v1/next"):
            q, t = urllib.parse.parse_qs(self.hvost), self.klyuch()
            w, a = q.get("wait", ["25"])[-1], q.get("ack", [""])[-1]
            if not re.fullmatch(r"\d{1,3}", w, re.A) or a and not re.fullmatch(r"q-[0-9a-f]{16}", a):
                raise hran.Beda("wait: seconds, 0 to 25; ack: a question id")
            r = agenty.sleduyushchij(t, min(25, int(w)), a)
            return self.otdat(200, r) if r else self.otdat(204)
        if (k, p) == ("GET", "/agent/v1/me"):
            return self.otdat(200, agenty.ya(self.klyuch()))
        if (k, p) == ("DELETE", "/agent/v1/me"):
            agenty.ubrat(agenty.kto(self.klyuch()))
            zhurnal("an agent has left")
            return self.otdat(204)
        m = re.fullmatch(r"/agent/v1/picture/([0-9a-f]{32})", p)
        if k == "GET" and m:
            x = agenty.snimok(self.klyuch(), m[1])
            if not x:
                raise hran.Beda("no such picture", "not_found", 404)
            return self.otdat(200, x[0], x[1])
        delo = {("POST", "/agent/v1/answer"): agenty.otvetit, ("POST", "/agent/v1/card"): agenty.karta, ("PUT", "/agent/v1/panels"): agenty.paneli_prinyat}.get((k, p))
        if delo:
            t = self.klyuch()
            agenty.kto(t)                                    # a stranger's body is not even read
            return self.otdat(200, delo(t, self.json_telo()))
        if (k, p) == ("PUT", "/agent/v1/face"):
            t = self.klyuch()
            agenty.kto(t)
            if self.ne_prochitano > 512_000:
                raise hran.Beda("the picture is over 512 KB", "too_large", 413)
            return self.otdat(200, agenty.lico(t, self.syroe()))
        if (k, p) == ("POST", "/agent/v1/look"):
            t = self.klyuch()
            self.telo(1000)
            return self.otdat(200, agenty.vzglyanut(t))
        raise hran.Beda("no such call, see skills/connect-agent/SKILL.md", "not_found", 404)

    def json_telo(self):
        if (self.headers.get("Content-Type") or "").partition(";")[0].strip().lower() != "application/json":      # a foreign web page cannot send this without asking the browser first
            raise hran.Beda("Content-Type: application/json", "bad_type", 415)
        return self.telo(100000)

    # ── the owner's door ──
    def get(self):
        p = self.put
        if p in OTKRYTO:
            with open(os.path.join(STATIC, OTKRYTO[p][0]), "rb") as f:
                return self.otdat(200, f.read(), OTKRYTO[p][1])
        if p == "/connect.md":                               # the page for agents, the same for everyone
            with open(os.path.join(N.PAPKA, "skills", "connect-agent", "SKILL.md"), "rb") as f:
                return self.otdat(200, f.read(), "text/markdown; charset=utf-8")
        if p == "/health":
            return self.otdat(200, {"alive": "communicator", "zhiva": "kommunikator"})
        if not self.sessiya():
            return self.otdat(401, {"error": "signin", "message": "sign in"})
        if p == "/kanal":
            return self.kanal()
        if p == "/api/vse":
            n = hran.poslednee()                             # the number first: what comes later will come again as an event, nothing is lost
            a = agenty.spisok()
            return self.otdat(200, {"n": n, "hozyain": N.HOZYAIN, "zhdat": N.ZHDAT_S, "golos": os.path.isfile(N.KLYUCH), "adres": N.ADRES, "agenty": a, "lenta": {x["id"]: hran.lenta(x["id"]) for x in a},
                                    "paneli": {x["id"]: agenty.paneli(x["id"]) for x in a}, "shapki": {x["id"]: agenty.shapka(x["id"]) for x in a}, "zayavka": agenty.zayavka(), "vzglyady": agenty.vzglyady(), "tur": hran.tur(), "versiya": N.VERSIYA, "novaya": NOVAYA[0]})
        if p == "/api/sob":
            return self.sob()
        m = re.fullmatch(r"/api/paneli/(home|a-[0-9a-f]{16})", p)
        if m:
            return self.otdat(200, {"paneli": agenty.paneli(m[1]), "shapka": agenty.shapka(m[1])} if agenty.est(m[1]) else {"paneli": [], "shapka": {"stroka": "", "knopki": [], "chasy": []}})
        m = re.fullmatch(r"/api/lico/(a-[0-9a-f]{16})", p)
        if m:
            k = agenty.portret(m[1])
            return self.otdat(200, k[0], k[1]) if k else self.otdat(404, {"error": "not_found", "message": "nothing here"})
        m = re.fullmatch(r"/api/kartinka/([0-9a-f]{32})", p)
        k = hran.kartinka(m[1]) if m else None
        return self.otdat(200, k[0], k[1]) if k else self.otdat(404, {"error": "not_found", "message": "nothing here"})

    def sob(self, sekund=20):
        """What happened after number posle, and how the agents are. Returns at once when there is something new."""
        q = urllib.parse.parse_qs(self.hvost).get("posle", [""])[0]
        if not re.fullmatch(r"\d{1,15}", q):
            raise hran.Beda("posle")
        do, sost = time.monotonic() + sekund, None
        while True:
            r = hran.sobytiya(int(q))
            s = {a["id"]: a["sost"] for a in agenty.spisok()}
            z = agenty.zayavka()
            if r or sost is not None and s != sost or time.monotonic() > do:
                return self.otdat(200, {"sob": r, "sost": s, "zayavka": z, "vzglyady": agenty.vzglyady(), "versiya": N.VERSIYA, "novaya": NOVAYA[0]})
            sost = s
            if not self.sessiya():
                return self.otdat(401, {"error": "signin", "message": "sign in"})
            time.sleep(0.3)

    def post(self):
        p = self.put
        if self.command != "POST":
            raise hran.Beda("no such call", "not_found", 404)
        if self.headers.get("Origin") != N.ADRES:                 # commands only from our own page
            raise vhod.Otkaz("адрес")
        if p.startswith("/api/vhod/"):
            j = self.telo(20000)
            if p == "/api/vhod/novyj-nachalo":
                return self.otdat(200, vhod.novyj_nachalo(j.get("ssylka")))
            if p == "/api/vhod/novyj-konec":
                vhod.novyj_konec(j)
                zhurnal("a passkey is added")
                return self.otdat(200, {"ok": True})
            if p == "/api/vhod/nachalo":
                return self.otdat(200, vhod.vojti_nachalo())
            if p == "/api/vhod/konec":
                t = vhod.vojti_konec(j)
                zhurnal("sign-in")
                return self.otdat(200, {"ok": True}, kuka=t)
            return self.otdat(404, {"error": "not_found", "message": "no such call"})
        s = self.sessiya()
        if not s:
            return self.otdat(401, {"error": "signin", "message": "sign in"})
        if p == "/api/snimok":                               # the page makes it smaller first; the bytes are checked, not the name
            if not 0 < self.ne_prochitano <= 4_000_000:
                raise hran.Beda("the picture is over 4 MB", "too_large", 413)
            return self.otdat(200, {"snimok": hran.snimok_prinyat(self.syroe())})
        j = self.telo(400000)
        if p == "/api/tur":
            return self.otdat(200, hran.tur_shag(j))
        if p == "/api/vyjti":
            vhod.vyjti(s)
            return self.otdat(200, {"ok": True}, kuka="")
        if p == "/api/agenty/kod":
            return self.otdat(200, agenty.novyj_kod())
        if p == "/api/agenty/kod-ubrat":
            agenty.ubrat_kod()
            return self.otdat(200, {"ok": True})
        if p == "/api/agenty/reshit":
            return self.otdat(200, agenty.reshit(j.get("id"), j.get("da")))
        if p == "/api/agenty/ponyal":
            return self.otdat(200, agenty.ponyal(j.get("id")))
        if p == "/api/agenty/ubrat":
            r = agenty.ubrat(j.get("id"))
            zhurnal("an agent is disconnected")
            return self.otdat(200, r)
        if p == "/api/vzglyad":
            return self.otdat(200, agenty.pokazat(j.get("id"), j.get("da"), j.get("ekran")))
        if p == "/api/nazhat":
            if type(j.get("n")) is not int or type(j.get("i")) is not int:
                raise hran.Beda("button")
            r = hran.nazhat(j["n"], j["i"])
            if not r:
                raise hran.Beda("this button was already pressed or has expired", "gone", 410)
            return self.otdat(200, {"id": r[1]})
        a = j.get("agent")
        if not agenty.est(a):
            raise hran.Beda("this agent is not connected", "no_agent", 404)
        yaz = j.get("yazyk") if j.get("yazyk") in N.NADPISI else "en"
        if p == "/api/pozyvnoj":
            if not os.path.isfile(N.KLYUCH):
                raise hran.Beda("no voice key: ./kom key", "no_voice", 409)
            tok, pr = pozyvnoj(next(x["imya"] for x in agenty.spisok() if x["id"] == a), yaz), secrets.token_urlsafe(24)
            with _zamok:
                t = time.time()
                for k in [k for k, v in _propuska.items() if v[1] < t]:
                    del _propuska[k]
                _propuska[pr] = (tok, t + 90)
            return self.otdat(200, {"propusk": pr})
        if p == "/api/sprosit":
            if j.get("vid") not in ("golos", "pismo"):
                raise hran.Beda("vid")
            t, sn = hran.tekst(j.get("tekst"), 4000), j.get("snimok")
            if sn is not None and not (isinstance(sn, str) and hran.kartinka(sn)):
                raise hran.Beda("no such picture", "gone", 410)
            with hran.baza(True) as b:
                id_ = hran.sprosit(a, j["vid"], t, self.repliki(j.get("do_etogo")), yaz, {"snimok": sn} if sn else None, b=b)
                if j["vid"] == "pismo":                       # spoken words come to the feed from the page as they were heard
                    hran.slovo(b, a, "ya", t, str=str(j.get("str") or "")[:40], vopros=id_, **({"snimok": sn} if sn else {}))
            return self.otdat(200, {"id": id_})
        if p == "/api/slovo":
            t = hran.tekst(j.get("tekst"), 4000)
            with hran.baza(True) as b:
                hran.slovo(b, a, "ya" if j.get("kto") == "ya" else "ona", t, str=str(j.get("str") or "")[:40])
            return self.otdat(200, {"ok": True})
        if p == "/api/razgovor":
            r = self.repliki(j.get("repliki"))
            if len(r) > 1:
                im = next(x["imya"] for x in agenty.spisok() if x["id"] == a)
                hran.sprosit(a, "razgovor", "\n".join(f"{N.HOZYAIN if k == 'ya' else im}: {x}" for k, x in r)[-7800:], yazyk=yaz)
            return self.otdat(200, {"ok": True})
        if p == "/api/blok":
            return self.otdat(200, agenty.blok_nazhat(a, j.get("id"), j.get("i"), j.get("t")))
        if p == "/api/bloki":
            return self.otdat(200, agenty.bloki(a, j.get("poryadok"), j.get("skryt")))
        raise hran.Beda("no such call", "not_found", 404)

    @staticmethod
    def repliki(r):
        return [(str(x[0]), str(x[1])[:600]) for x in (r if isinstance(r, list) else [])[-400:] if isinstance(x, list) and len(x) == 2 and str(x[1]).strip()]

    def kanal(self):
        """The channel to Gemini: bytes both ways as they are. The pass works once and lives a minute and a half."""
        pr = urllib.parse.parse_qs(self.hvost).get("p", [""])[0]
        with _zamok:
            tok, do = _propuska.pop(pr, ("", 0))
            mozhno = do > time.time() and _kanaly[0] < 4
            _kanaly[0] += mozhno
        self.close_connection = True
        if not mozhno:
            return self.otdat(403, {"error": "pass", "message": "the pass is used or old"})
        verh = None
        try:
            if self.headers.get("Origin") != N.ADRES or self.headers.get("Upgrade", "").lower() != "websocket":
                return self.otdat(403, {"error": "refused", "message": "refused"})
            if GEMINI:
                h, port = GEMINI.split(":")
                verh = socket.create_connection((h, int(port)), timeout=15)
            else:
                verh = ssl.create_default_context().wrap_socket(socket.create_connection((G_HOST, 443), timeout=15), server_hostname=G_HOST)
            z = [f"GET {WS_PUT}?access_token={urllib.parse.quote(tok, safe='')} HTTP/1.1", f"Host: {G_HOST}", "Upgrade: websocket", "Connection: Upgrade"]
            z += [f"{k}: {self.headers[k]}" for k in ("Sec-WebSocket-Key", "Sec-WebSocket-Version", "Sec-WebSocket-Extensions") if self.headers.get(k)]
            verh.sendall(("\r\n".join(z) + "\r\n\r\n").encode())
            verh.settimeout(120)
            self.connection.settimeout(120)
            zhurnal("voice channel is open")

            def trub(ot, ku):
                try:
                    while True:
                        b = ot.recv(65536)
                        if not b:
                            break
                        ku.sendall(b)
                except OSError:
                    pass
                for x in (ot, ku):
                    try:
                        x.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
            th = threading.Thread(target=trub, args=(verh, self.connection), daemon=True)
            th.start()
            konec, kto = threading.Event(), self.sessiya()

            def storozh():                       # signed out or revoked: the talk closes at once
                while not konec.wait(2):
                    try:
                        zhiv = vhod.nasha(kto)
                    except Exception:
                        zhiv = False
                    if not zhiv:
                        try:
                            self.connection.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
                        return
            threading.Thread(target=storozh, daemon=True).start()
            try:
                trub(self.connection, verh)
            finally:
                konec.set()
            th.join(5)
            zhurnal("voice channel is closed")
        finally:
            if verh:
                verh.close()
            with _zamok:
                _kanaly[0] -= 1


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def handle_error(self, request, client_address):
        pass


NOVAYA = [""]      # a newer version seen on the project's page; the owner installs it, the program never does


def _nomer(t):
    return tuple(int(x) for x in t.split(".")) if re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,2}", t, re.A) else ()


def novosti():
    """Once a day: is there a newer VERSION. Nothing about this machine is sent. No answer: silence."""
    while True:
        try:
            with urllib.request.urlopen(urllib.request.Request(N.OBNOVLENIYA_ADRES, headers={"User-Agent": "communicator"}), timeout=15) as o:
                v = o.read(40).decode("ascii", "replace").strip()
            NOVAYA[0] = v if _nomer(v) > _nomer(N.VERSIYA) else ""
        except (OSError, ValueError, http.client.HTTPException):
            pass
        time.sleep(86400)


def uborka():
    while True:
        try:
            hran.uborka()
        except Exception as e:
            zhurnal("cleaning", type(e).__name__)
        time.sleep(3600)


if __name__ == "__main__":
    os.umask(0o077)
    b = N.beda()
    if b:
        raise SystemExit("Settings (.env):\n  " + "\n  ".join(b))
    hran.papki()
    agenty.pri_zapuske()
    try:
        srv = Server(("127.0.0.1", N.PORT), Zapros)
    except OSError as e:
        raise SystemExit(f"Port {N.PORT} is taken by another program. Put a free one into COMM_PORT; ss -ltn shows the taken ones" if e.errno == errno.EADDRINUSE else f"Port {N.PORT} did not open: {e.strerror}")
    threading.Thread(target=uborka, daemon=True).start()
    if N.OBNOVLENIYA:
        threading.Thread(target=novosti, daemon=True).start()
    zhurnal(f"listening on 127.0.0.1:{N.PORT}, address {N.ADRES}")
    if N.LOKALNO:      # a cookie on localhost does not tell ports apart
        zhurnal("localhost is only for trying it on your own computer: other programs on this computer, opened in the same browser, can see the sign-in. For real use take your own domain with https")
    srv.serve_forever()
