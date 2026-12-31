"use strict";
/* One menu. It holds the panels of the agent on the screen; the row of agents above is switching, not a menu. Everything an agent sent goes in as text only. */
const $ = i => document.getElementById(i), spat = ms => new Promise(r => setTimeout(r, ms));
const el = (t, k, x) => { const e = document.createElement(t); if (k) e.className = k; if (x !== undefined) e.textContent = x; return e; };
const znak = d => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", d); s.append(p); return s; };
const knop = (k, x, f) => { const b = el("button", k, x); b.type = "button"; b.onclick = f; return b; };

/* ── languages: one file each ── */
const YAZYKI = { en: "English", ru: "Русский", uz: "Özbekça", es: "Español", de: "Deutsch", zh: "中文" };
let SLOVA = {}, ZAPAS = {}, YAZ = "en";
const T = (k, d) => { let s = SLOVA[k] ?? ZAPAS[k] ?? k; if (d) for (const x in d) s = s.replaceAll("{" + x + "}", d[x]); return s; };
function yazBrauzera() { let s = ""; try { s = localStorage.getItem("komm.yazyk"); } catch (e) {} if (YAZYKI[s]) return s; for (const x of navigator.languages || [navigator.language || ""]) { const k = x.toLowerCase().slice(0, 2); if (YAZYKI[k]) return k; } return "en"; }
async function yazyk(k, pomni) {
  const vz = async x => (await fetch("/lang/" + x + ".json")).json(); if (!ZAPAS.menu) ZAPAS = await vz("en"); SLOVA = k === "en" ? ZAPAS : await vz(k); YAZ = k; document.documentElement.lang = k === "zh" ? "zh-Hans" : k === "uz" ? "uz-Latn" : k;
  if (pomni) try { localStorage.setItem("komm.yazyk", k); } catch (e) {}
  for (const e of document.querySelectorAll("[data-t]")) e.textContent = T(e.dataset.t); for (const e of document.querySelectorAll("[data-aria]")) { e.setAttribute("aria-label", T(e.dataset.aria)); if (e.tagName === "BUTTON") e.title = T(e.dataset.aria); }
}

/* ── the menu ── */
const M = {
  gde: "", kod: null, tik: 0,
  paneli: () => (JA && JA.paneli[TEK] || []).filter(x => !x.skryt),
  pervoe: () => TUR.idet() ? [["s:tur", T("tur")]] : [], svoi: () => [["s:agenty", T("agenty")], ["s:nastrojki", T("nastrojki")]],
  sost() { return [...M.pervoe(), ...M.paneli().map(x => ["p:" + x.id, x.imya]), ...M.svoi()]; },
  spisok(on) {
    const s = $("spisok"); if (!on) { if (s.hidden) return; const f = s.contains(document.activeElement); s.hidden = $("ten").hidden = true; $("k-menu").setAttribute("aria-expanded", "false"); if (f) $("k-menu").focus(); return; }
    s.textContent = ""; const st = (id, im, k) => { const b = knop("st" + (k || ""), undefined, () => M.otkryt(id)); b.dataset.bl = id; b.append(el("span", "", im), znak("M6 9l6 6 6-6")); if (id === M.gde) b.setAttribute("aria-current", "true"); s.append(b); };
    const p = M.paneli(); for (const [i, n] of M.pervoe()) st(i, n); for (const x of p) st("p:" + x.id, x.imya); if (!p.length && TEK) s.append(el("p", "", T("net_blokov", { imya: imyaAgenta(TEK) }))); s.append(el("hr")); for (const [i, n] of M.svoi()) st(i, n, " tih");
    s.hidden = $("ten").hidden = false; $("k-menu").setAttribute("aria-expanded", "true"); s.querySelector("button").focus({ preventScroll: true });
  },
  otkryt(id, fokus = true) {
    M.spisok(false); if (id !== "s:dobavit") M.kodUbrat(); M.gde = id; const t = $("b-telo"); t.textContent = ""; $("blok").hidden = false; $("blok").scrollTop = 0;
    const imya = id.startsWith("p:") ? (M.paneli().find(x => "p:" + x.id === id) || {}).imya : T(id.slice(2)); if (imya === undefined) return M.zakryt();
    $("b-imya").textContent = imya; $("blok").setAttribute("aria-label", imya); (id.startsWith("p:") ? M.panel : M[id.slice(2)])(t, id); M.knopka(); if (fokus) $("b-imya").focus({ preventScroll: true });
    if (id.startsWith("p:") || !M.paneli().length && id !== "s:tur" && id !== "s:dobavit") TUR.shag("menyu"); TUR.vid();
  },
  shire(on) { document.body.classList.toggle("shir", on); $("b-shire").setAttribute("aria-pressed", on); },
  zakryt() { if (!M.gde) return; M.kodUbrat(); M.gde = ""; $("blok").hidden = true; M.shire(false); $("b-telo").textContent = ""; M.knopka(); TUR.vid(); },
  nazad() { if (M.gde === "s:dobavit") return M.otkryt("s:agenty"); M.zakryt(); M.spisok(true); },
  knopka() { const p = M.gde && ($("b-imya").textContent.length <= 18 ? $("b-imya").textContent : ""); $("k-menu").firstElementChild.textContent = p || T("menu"); $("k-menu").setAttribute("aria-label", p ? T("menu") + ": " + p : T("menu")); },
  obnovit() { if (!$("spisok").hidden) M.spisok(true); if (M.gde && M.gde !== "s:dobavit") { const y = $("blok").scrollTop, f = document.activeElement && $("b-telo").contains(document.activeElement); M.otkryt(M.gde, f); $("blok").scrollTop = y; } },
  panel(t, id) {
    const p = M.paneli().find(x => "p:" + x.id === id), a = TEK;
    if (!p.stroki.length) t.append(el("p", "sv", T("pusto_blok")));
    p.stroki.forEach((r, i) => { const e = r.a ? knop("ps", undefined, async () => { e.disabled = true; try { sprosheno((await api("/api/blok", { agent: a, id: p.id, i, t: r.t })).id, a); if (matchMedia("(max-width:819px)").matches) M.zakryt(); } catch (x) { if (JA) beda(x); } e.disabled = false; }) : el("div", "ps"); e.append(el("span", "", r.t)); if (r.z) e.append(el("small", "", r.z)); if (r.a) { e.title = r.a; e.append(znak("M6 9l6 6 6-6")); } t.append(e); });
    if (Date.now() / 1000 - p.kogda > 86400) t.append(el("p", "sv", T("obnovleno", { kogda: new Date(p.kogda * 1000).toLocaleDateString(document.documentElement.lang, { day: "numeric", month: "long" }) })));
  },
  tur(t) {
    const g = JA.tur.gotovo, s = TUR.seychas(), o = el("ol", "sh"); for (const k of TUR.shagi()) { const e = el("li", g.includes(k) ? "est" : k === s ? "tek" : ""); const d = el("div"); d.append(el("b", "", T("tur_" + k))); if (k === s) { d.append(el("p", "", T("tur_" + k + "_t"))); if (k === "reshenie") d.append(TUR.vybor()); } if (g.includes(k)) d.append(el("span", "skryt", T("sdelano"))); e.append(znak("M5 13l4 4L19 7"), d); o.append(e); }
    t.append(o); if (!s) t.append(el("p", "itog", T("tur_konec"))); t.append(knop("mal", T("tur_ubrat"), () => TUR.ubrat(true)));
  },
  obnovlenie(t) {
    const k = "git pull && bash install.sh"; t.append(el("p", "sv", T("obnovlenie_t")), el("p", "kop", k), knop("glav", T("skopirovat_k"), async e => { const b = e.currentTarget; try { await navigator.clipboard.writeText(k); b.textContent = T("skopirovano"); } catch (x) { getSelection().selectAllChildren(t.querySelector(".kop")); } }));
  },
  agenty(t) {
    for (const a of JA.agenty) {
      const r = el("div", "az"), d = el("div"); r.dataset.c = a.cvet; r.dataset.sost = a.sost; d.append(el("b", "", a.imya), el("small", "", a.svoj ? T("zdes") : a.o_sebe || T("s_" + a.sost))); r.append(avatar(a), d);
      if (!a.svoj) r.append(knop("mal", T("otklyuchit"), () => okno({ imya: T("otklyuchit_v", { imya: a.imya }), telo: [T("otklyuchit_t")], da: T("otklyuchit"), net: T("otmena"), sdelat: async da => { if (da) await api("/api/agenty/ubrat", { id: a.id }); } }))); t.append(r);
    }
    t.append(knop("glav", T("dobavit"), () => M.otkryt("s:dobavit")));
  },
  async dobavit(t) {
    const t0 = ++M.tik; let k; try { k = await api("/api/agenty/kod", {}); } catch (e) { if (JA) beda(e); return; } if (t0 !== M.tik || M.gde !== "s:dobavit") return api("/api/agenty/kod-ubrat", {}).catch(() => {});
    M.kod = k.kod; const do_ = Date.now() + k.sek * 1000, slova = T("agentu", { adres: JA.adres, kod: k.kod, str: JA.adres + "/connect.md" }), ch = el("p", "sv"), kd = el("p", "kod", k.kod.slice(0, 4) + " " + k.kod.slice(4)), kp = el("p", "kop", slova);
    t.textContent = ""; t.append(el("p", "sv", T("dobavit_t")), kd, ch, kp, knop("glav", T("skopirovat"), async e => { const b = e.currentTarget; try { await navigator.clipboard.writeText(slova); b.textContent = T("skopirovano"); } catch (x) { getSelection().selectAllChildren(kp); } }));
    const tik = () => { if (t0 !== M.tik) return; const s = Math.max(0, Math.round((do_ - Date.now()) / 1000)); ch.textContent = T("ostalos", { t: Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0") }); if (!s) return M.kodKonec(T("kod_vyshel")); setTimeout(tik, 500); }; tik();
  },
  kodKonec(slovo) { if (M.gde !== "s:dobavit") return; M.tik++; M.kod = null; const t = $("b-telo"); t.textContent = ""; t.append(el("p", "sv", slovo), knop("glav", T("novyj_kod"), () => M.otkryt("s:dobavit"))); },
  kodUbrat() { M.tik++; if (M.kod) { M.kod = null; if (JA) api("/api/agenty/kod-ubrat", {}).catch(() => {}); } },
  nastrojki(t) {
    t.append(el("h3", "", T("yazyk"))); const y = el("div", "yaz"); for (const k in YAZYKI) { const b = knop("mal", YAZYKI[k], async () => { await yazyk(k, true); nadpisi(); M.otkryt("s:nastrojki"); }); b.lang = k; b.setAttribute("aria-pressed", k === YAZ); y.append(b); } t.append(y);
    const p = JA.paneli[TEK] || [], a = TEK;
    if (p.length) { t.append(el("h3", "", T("bloki", { imya: imyaAgenta(TEK) }))); const zap = async q => { JA.paneli[a] = q; M.otkryt("s:nastrojki", false); try { await api("/api/bloki", { agent: a, poryadok: q.map(x => x.id), skryt: q.filter(x => x.skryt).map(x => x.id) }); } catch (e) { if (JA) beda(e); } };
      p.forEach((x, i) => { const r = el("div", "az" + (x.skryt ? " skr" : "")), d = el("div"), v = knop("ik", undefined, () => { const q = p.slice(); q.splice(i - 1, 0, q.splice(i, 1)[0]); zap(q); }); d.append(el("b", "", x.imya)); v.append(znak("M12 19V6M6 11l6-6 6 6")); v.title = T("vyshe"); v.setAttribute("aria-label", T("vyshe") + ": " + x.imya); v.disabled = !i;
        r.append(d, v, knop("mal", T(x.skryt ? "pokazat" : "skryt"), () => zap(p.map((z, j) => j === i ? { ...z, skryt: !z.skryt } : z)))); t.append(r); }); }
    if (document.fullscreenEnabled) { t.append(el("h3", "", T("ekran"))); t.append(knop("mal", T(document.fullscreenElement ? "vyjti_ekran" : "ves_ekran"), () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).then(() => M.obnovit(), () => {}))); }
    if (JA.tur.skryt) { t.append(el("h3", "", T("tur"))); t.append(knop("mal", T("pokazat"), () => TUR.ubrat(false))); }
    t.append(el("h3", "", T("vhod"))); t.append(knop("mal", T("vyjti"), async () => { try { await api("/api/vyjti", {}); } catch (e) {} zakryto(); }));
  },
  /* by voice: the name is looked up here, the list of names never goes to the voice model */
  poSlovu(s, L) {
    const W = slova_(s); let luch = null, ves = 0; for (const [id, im] of L) { const N = slova_(im); if (!N.length) continue; let v = 0; for (const n of N) { let m = 0; for (const w of W) m = Math.max(m, blizko(w, n)); if (m >= .6) v += m; } v /= N.length; if (v > ves + 1e-9) { ves = v; luch = id; } } return ves >= .5 ? luch : null;
  }
};
const slova_ = s => String(s || "").toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "").match(/\p{Script=Han}|[\p{L}\p{N}]{2,}/gu) || [];
function blizko(a, b) { if (a === b) return 1; let i = 0; while (i < a.length && a[i] === b[i]) i++; return i < 3 ? 0 : i / Math.max(a.length, b.length); }
$("k-menu").onclick = () => M.spisok($("spisok").hidden); $("ten").onclick = () => M.spisok(false); $("b-nazad").onclick = M.nazad; $("b-shire").onclick = () => M.shire(!document.body.classList.contains("shir")); $("b-zakryt").onclick = () => { M.zakryt(); $("k-menu").focus(); };
$("spisok").addEventListener("keydown", e => { const d = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (!d && e.key !== "Tab") return; e.preventDefault(); const b = [...$("spisok").querySelectorAll("button")], i = b.indexOf(document.activeElement); b[(i + (d || (e.shiftKey ? -1 : 1)) + b.length) % b.length].focus(); });

/* ── the guided start: a step is ticked by what happened, not by anybody's word ── */
const TUR = {
  SHAGI: ["golos", "perebit", "delo", "menyu", "snimok", "reshenie"], snimki: new Set(), ya: "",
  idet: () => !!(JA && JA.tur && !JA.tur.skryt && JA.agenty.length), shagi: () => TUR.SHAGI.filter(k => JA.golos || k !== "golos" && k !== "perebit" || JA.tur.gotovo.includes(k)), seychas: () => TUR.shagi().find(k => !JA.tur.gotovo.includes(k)) || "",
  async shag(k) { if (!TUR.idet() || JA.tur.gotovo.includes(k)) return; JA.tur.gotovo.push(k); TUR.vid(); if (M.gde === "s:tur") M.obnovit(); TUR.skazat(false); try { await api("/api/tur", { shag: k }); } catch (e) {} },
  async ubrat(da) { try { JA.tur = await api("/api/tur", { skryt: da }); } catch (e) { if (JA) beda(e); return; } if (da) M.zakryt(); else M.otkryt("s:tur"); TUR.vid(); },
  vybor() { const r = el("div", "stroka"); r.append(knop("mal", T("da"), () => TUR.shag("reshenie")), knop("mal", T("popravlyu"), () => TUR.shag("reshenie"))); return r; },
  vid() {      /* one step under the face; the whole list is a section of the menu */
    const e = $("tur"), s = TUR.idet() && TUR.seychas(); e.textContent = ""; e.hidden = !TUR.idet() || M.gde === "s:tur"; if (e.hidden) return; const x = knop("ik", undefined, () => TUR.ubrat(true)); x.append(znak("M6 6l12 12M18 6L6 18")); x.title = T("tur_ubrat"); x.setAttribute("aria-label", x.title);
    const d = el("div"); d.append(el("b", "", s ? (JA.tur.gotovo.length + 1) + "/" + TUR.shagi().length + " · " + T("tur_" + s) : T("tur")), el("p", "", T(s ? "tur_" + s + "_t" : "tur_konec"))); if (s === "reshenie") d.append(TUR.vybor()); e.append(d, x);
  },
  slyshno(kto, t) {      /* she repeated the name: a word of the last phrase came back */
    if (kto === "ya") { TUR.ya = t; return; } if (!TUR.ya || !TUR.idet() || JA.tur.gotovo.includes("golos")) return; const W = slova_(TUR.ya).filter(x => x.length > 2 || /\p{Script=Han}/u.test(x)), O = slova_(t), han = /\p{Script=Han}{2}/u;
    if (W.some(w => O.some(o => blizko(w, o) >= .7) || han.test(w) && [...w].some((_, i) => i && t.includes(w.slice(i - 1, i + 1))))) TUR.shag("golos");
  },
  skazat(pervyj) { if (G.on && TUR.idet()) skazhiTur(TUR.seychas(), pervyj); }
};

/* ── a question on top of everything: an agent asks to connect, asks to look, disconnecting ── */
let OK = null;
function okno(o) {      /* {klyuch, imya, telo: [text or node], da, net, sdelat(true|false)} */
  if (OK && o.klyuch && OK.klyuch === o.klyuch && OK.sut === o.sut) return; if (OK) oknoUbrat(); OK = { ...o, bylo: document.activeElement }; $("o-imya").textContent = o.imya; const t = $("o-telo"); t.textContent = ""; for (const x of o.telo) if (x) t.append(typeof x === "string" ? el("p", "", x) : x);
  $("o-da").textContent = o.da; $("o-net").textContent = o.net; $("okno").hidden = false; $("o-net").focus();
}
function oknoUbrat() { if (!OK) return; const b = OK.bylo; OK = null; $("okno").hidden = true; if (b && b.isConnected) b.focus({ preventScroll: true }); }
async function oknoOtvet(da) { const o = OK; if (!o) return; for (const b of [$("o-da"), $("o-net")]) b.disabled = true; try { await o.sdelat(da); } catch (e) { if (JA) beda(e); } for (const b of [$("o-da"), $("o-net")]) b.disabled = false; if (OK === o) oknoUbrat(); }
$("o-da").onclick = () => oknoOtvet(true); $("o-net").onclick = () => oknoOtvet(false);
$("okno").addEventListener("keydown", e => { if (e.key !== "Tab") return; e.preventDefault(); (document.activeElement === $("o-net") ? $("o-da") : $("o-net")).focus(); });
