"""Вход по отпечатку (WebAuthn). Ключ заводится только по одноразовой ссылке с сервера (kom.py vhod, 15 минут), отпечаток обязателен.
Отпечаток не покидает телефон: здесь лежат открытые ключи и хеши сессий, файл 600. Сессия живёт в куке, странице она не видна."""
import base64, fcntl, hashlib, hmac, json, os, secrets, threading, time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa

import nastrojki as N

FAJL = os.path.join(N.DANNYE, "vhod.json")
KUKA = "kom" if N.LOKALNO else "__Host-kom"
SROK = N.VHOD_CHASOV * 3600
# Домен ключа бывает общим с другим приложением. Телефон хранит один отпечаток на пару «домен + номер человека»: номер свой, чтобы не затереть соседний
IMYA = f"{N.HOZYAIN} · Communicator"
_potok = threading.Lock()
_SEKRET = secrets.token_bytes(32)      # вызов подписан нами и сам несёт срок: чужой поток запросов памяти не занимает и хозяину не мешает
_bylo = {}                       # вызовы, по которым уже вошли


class Otkaz(Exception):
    pass


class _Zamok:
    """Между потоками и процессами: отзыв из kom.py не должен затереться одновременным входом."""
    def __enter__(self):
        _potok.acquire()
        try:
            os.makedirs(N.DANNYE, mode=0o700, exist_ok=True)
            self.f = os.open(FAJL + ".zamok", os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(self.f, fcntl.LOCK_EX)
        except BaseException:
            _potok.release()
            raise

    def __exit__(self, *a):
        os.close(self.f)
        _potok.release()


def _chej():
    """Случайный номер человека, один на установку."""
    p = os.path.join(N.DANNYE, "chej")
    with _Zamok():
        try:
            with open(p, "rb") as f:
                b = f.read()
            if len(b) == 16:
                return b
        except FileNotFoundError:
            pass
        b = secrets.token_bytes(16)
        with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(b)
        return b


def _hesh(t):
    return hashlib.sha256(t.encode()).hexdigest()


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def raz64(s):
    if not isinstance(s, str) or len(s) > 8000:
        raise Otkaz("поле")
    try:
        return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    except ValueError:
        raise Otkaz("поле")


def _chitat():
    try:
        with open(FAJL, encoding="utf-8") as f:
            d = json.load(f)
        return {"klyuchi": list(d["klyuchi"]), "sessii": dict(d["sessii"]), "ssylki": dict(d["ssylki"])}
    except FileNotFoundError:
        return {"klyuchi": [], "sessii": {}, "ssylki": {}}
    # испорченный файл — ошибка наружу: молча начать с пустого значило бы потерять ключи


def _pisat(d):
    t = time.time()
    d["sessii"] = {k: v for k, v in d["sessii"].items() if v > t}
    d["ssylki"] = {k: v for k, v in d["ssylki"].items() if v > t}
    vr = FAJL + ".novyj"
    with os.fdopen(os.open(vr, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(vr, FAJL)


def ssylka(minut=15):
    t = secrets.token_urlsafe(32)
    with _Zamok():
        d = _chitat()
        d["ssylki"] = {_hesh(t): time.time() + minut * 60}      # новая ссылка гасит прежние
        _pisat(d)
    return t


def _ssylka_zhiva(d, t):
    return isinstance(t, str) and d["ssylki"].get(_hesh(t), 0) > time.time()


def _metka(vid, telo):
    return hmac.new(_SEKRET, vid.encode() + b"|" + telo, hashlib.sha256).digest()[:16]


def _vyzov(vid):
    telo = int(time.time()).to_bytes(8, "big") + secrets.token_bytes(16)
    return b64(telo + _metka(vid, telo))


def _klient(s, vid):
    """clientDataJSON: тот вид, наш адрес, наш свежий вызов. → (сырые данные, вызов)"""
    syr = raz64(s)
    try:
        d = json.loads(syr)
    except ValueError:
        raise Otkaz("данные")
    if not isinstance(d, dict) or d.get("type") != vid or d.get("origin") != N.ADRES or d.get("crossOrigin") is True:
        raise Otkaz("адрес")
    v = raz64(d.get("challenge"))
    if len(v) != 40 or not hmac.compare_digest(v[24:], _metka(vid, v[:24])) or not 0 <= time.time() - int.from_bytes(v[:8], "big") <= 180:
        raise Otkaz("вызов")
    return syr, v


def _odin_raz(v):
    t = time.time()
    with _potok:
        for k in [k for k, x in _bylo.items() if x < t]:
            del _bylo[k]
        if v in _bylo:
            raise Otkaz("вызов")
        _bylo[v] = t + 200


def novyj_nachalo(t):
    if not _ssylka_zhiva(_chitat(), t):
        raise Otkaz("ссылка")
    return {"challenge": _vyzov("webauthn.create"), "rp": {"id": N.DOMEN_KLYUCHA, "name": "Mila Communicator"},
            "user": {"id": b64(_chej()), "name": IMYA, "displayName": IMYA},
            "pubKeyCredParams": [{"type": "public-key", "alg": -7}, {"type": "public-key", "alg": -257}],
            "authenticatorSelection": {"userVerification": "required", "residentKey": "required", "requireResidentKey": True},
            "attestation": "none", "timeout": 120000}


def novyj_konec(j):
    syr = raz64(j.get("klyuch"))
    alg, nomer = j.get("alg"), j.get("id")
    if alg not in (-7, -257) or not isinstance(nomer, str) or not 8 <= len(nomer) <= 1400:
        raise Otkaz("ключ")
    try:
        kl = serialization.load_der_public_key(syr)
    except ValueError:
        raise Otkaz("ключ")
    if not (alg == -7 and isinstance(kl, ec.EllipticCurvePublicKey) and kl.curve.name == "secp256r1" or alg == -257 and isinstance(kl, rsa.RSAPublicKey) and kl.key_size >= 2048):
        raise Otkaz("ключ")
    _klient(j.get("klient"), "webauthn.create")
    with _Zamok():
        d = _chitat()
        if not _ssylka_zhiva(d, j.get("ssylka")):
            raise Otkaz("ссылка")
        del d["ssylki"][_hesh(j["ssylka"])]
        if any(k["id"] == nomer for k in d["klyuchi"]):
            raise Otkaz("ключ уже есть")
        d["klyuchi"].append({"id": nomer, "alg": alg, "klyuch": j["klyuch"], "kogda": time.strftime("%Y-%m-%d %H:%M"), "chem": str(j.get("chem") or "")[:60]})
        _pisat(d)


def vojti_nachalo():
    return {"challenge": _vyzov("webauthn.get"), "rpId": N.DOMEN_KLYUCHA, "userVerification": "required", "timeout": 120000}


def vojti_konec(j):
    """→ новая сессия (строка для куки)"""
    kl = next((k for k in _chitat()["klyuchi"] if k["id"] == j.get("id")), None)
    if not kl:
        raise Otkaz("ключ не наш")
    syr, vyz = _klient(j.get("klient"), "webauthn.get")
    ad = raz64(j.get("dannye"))
    if len(ad) < 37 or ad[:32] != hashlib.sha256(N.DOMEN_KLYUCHA.encode()).digest():
        raise Otkaz("домен")
    if not (ad[32] & 1 and ad[32] & 4):
        raise Otkaz("без отпечатка")
    otk, podpis, chto = serialization.load_der_public_key(raz64(kl["klyuch"])), raz64(j.get("podpis")), ad + hashlib.sha256(syr).digest()
    try:
        if kl["alg"] == -7:
            otk.verify(podpis, chto, ec.ECDSA(hashes.SHA256()))
        else:
            otk.verify(podpis, chto, padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        raise Otkaz("подпись")
    _odin_raz(vyz)
    t = secrets.token_urlsafe(32)
    with _Zamok():
        d = _chitat()
        if not any(k["id"] == kl["id"] for k in d["klyuchi"]):   # отозвали, пока проверяли подпись
            raise Otkaz("ключ не наш")
        d["sessii"][_hesh(t)] = time.time() + SROK
        _pisat(d)
    return t


def nasha(t):
    return bool(t) and _chitat()["sessii"].get(_hesh(t), 0) > time.time()


def vyjti(t):
    with _Zamok():
        d = _chitat()
        d["sessii"].pop(_hesh(t or ""), None)
        _pisat(d)


def otozvat():
    with _Zamok():
        n = len(_chitat()["klyuchi"])
        _pisat({"klyuchi": [], "sessii": {}, "ssylki": {}})
    return n


def skolko():
    return len(_chitat()["klyuchi"])
