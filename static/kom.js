"use strict";
/* Mila Communicator: the page. Everything from outside goes in as text only. There are no keys here: we reach Gemini through our own server with a one-time pass. */
const u8 = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
const b64 = b => { const a = new Uint8Array(b); let s = ""; for (let i = 0; i < a.length; i += 8192) s += String.fromCharCode(...a.subarray(i, i + 8192)); return btoa(s); };
const b64u = b => b64(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const STR = Math.random().toString(36).slice(2) + Date.now().toString(36);      // this page: its own spoken lines do not come back to it
let JA = null, TEK = "", POSLE = 0, SLUSH = 0, SLOVO = ["gruzhus"];
const slovo = (k, d) => { SLOVO = [k, d]; $("slovo").textContent = k ? T(k, d) : ""; };
class Zakryto extends Error {}
async function api(put, telo) {
  const r = await fetch(put, telo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(telo) } : { cache: "no-store" });
  if (r.status === 401) { zakryto(); throw new Zakryto(); }
  const j = await r.json(); if (!r.ok) throw Object.assign(new Error(j.message || "failure"), { j, kod: j.error }); return j;
}
const beda = e => { if (e instanceof Zakryto) return; slovo({ gone: "b_pozdno", changed: "b_izmenilos", no_agent: "b_net_agenta", busy: "b_zanyat", too_many_agents: "b_mnogo", no_voice: "bez_golosa" }[e.kod] || "b_sboj"); };
const agent = id => JA && JA.agenty.find(a => a.id === id), imyaAgenta = id => (agent(id) || {}).imya || "", bukva = s => ([...String(s).replace(/[^\p{L}\p{N}]/gu, "")][0] || "•").toUpperCase();

/* ── sign-in with a passkey ── */
let SSYLKA = "";
function ssylka() { const m = /^#(?:signin|vhod)=([\w-]{20,100})$/.exec(location.hash); if (m) SSYLKA = m[1]; return !!m; }      // the link stays in the address until it is used: "Open in Safari" and a reload take the address, not our memory
function ssylkaVsyo() { SSYLKA = ""; if (location.hash) history.replaceState(null, "", "/"); }      // used or dead: no place for it in the address or the history
/* A page opened inside Telegram, Instagram and the like: passkeys do not work there. We say where to go and take the unspent link along. An icon on the home screen is not such a window */
const VNUTRI = (() => {
  const u = navigator.userAgent, ios = /iPhone|iPad|iPod/.test(u) || /Macintosh/.test(u) && navigator.maxTouchPoints > 1, an = /Android/.test(u); if (!ios && !an || navigator.standalone || matchMedia("(display-mode: standalone)").matches) return "";
  return /Telegram|Instagram|FBAN|FBAV|FB_IAB|WhatsApp|Line\/|MicroMessenger|VKAndroidApp|VKClient|Snapchat|musical_ly|Bytedance|TikTok|Twitter|LinkedInApp|Pinterest/i.test(u) || window.TelegramWebviewProxy || window.TelegramWebview || ios && !/Safari\//.test(u) || an && /; wv\)/.test(u) ? "app" : "";
})();
const IOS = /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent), AN = /Android/.test(navigator.userAgent), BR = IOS ? "Safari" : "Chrome", KASANIE = navigator.maxTouchPoints > 0;
const svoyaSsylka = () => location.origin + "/" + (SSYLKA ? "#signin=" + SSYLKA : "");
function vidOkna(on) {
  $("v-okno").hidden = !on; $("vhod").classList.toggle("vnutri", !!VNUTRI); $("v-otkryt").hidden = $("v-kak").hidden = !VNUTRI; $("v-chto").textContent = VNUTRI ? T("v_okne", { br: BR }) : IOS || AN ? T("v_ne_vyhodit", { br: BR }) : T("v_ne_vyhodit_dr"); if (!on || !VNUTRI) return; const u = svoyaSsylka();      // an ordinary browser: we do not blame another app and do not call from Safari to Safari
  $("v-otkryt").href = IOS ? "x-safari-" + u : u.replace(/^https?:/, "intent:") + "#Intent;scheme=" + location.protocol.slice(0, -1) + ";package=com.android.chrome;end";
}
$("v-kopir").onclick = async () => {
  const u = svoyaSsylka(); let da = false; try { await navigator.clipboard.writeText(u); da = true; } catch (e) { const t = document.createElement("textarea"); t.value = u; t.style.position = "fixed"; t.style.opacity = "0"; document.body.append(t); t.select(); try { da = document.execCommand("copy"); } catch (x) {} t.remove(); }
  $("v-skop").textContent = da ? IOS || AN ? T("v_skop", { br: BR }) : T("v_skop_dr") : u;
};

function vidVhoda() { $("palec").textContent = T(SSYLKA ? "zapomnit_palec" : "vojti"); slovo(SSYLKA ? KASANIE ? "pervyj_vhod" : "pervyj_vhod_k" : "vhod_zakryt"); $("v-otkryt").textContent = T("v_otkryt", { br: BR }); $("v-kak").textContent = T(IOS ? "v_kak_i" : "v_kak_a"); $("v-kopir").textContent = T("v_kopir"); $("v-skop").textContent = ""; vidOkna(VNUTRI); }
function zakryto() { JA = null; TEK = ""; SLUSH++; if (G.on) stop(); oknoUbrat(); M.spisok(false); M.zakryt(); $("verh").hidden = $("niz").hidden = $("pusto").hidden = $("plashka").hidden = true; video(null); $("lenty").textContent = ""; LENTY.clear(); $("imya").textContent = "Mila Communicator"; document.title = "Mila Communicator"; delete $("kto").dataset.c; $("kto").classList.remove("s-foto"); $("foto").src = "/icon-512.png"; lico("net"); $("vhod").hidden = false; vidVhoda(); pokoj(); }
$("palec").onclick = async () => {
  $("palec").disabled = true; $("v-beda").textContent = "";
  try {
    if (!window.PublicKeyCredential) throw Object.assign(new Error(), { k: "v_brauzer" });
    if (SSYLKA) {
      const o = await api("/api/vhod/novyj-nachalo", { ssylka: SSYLKA }), c = await navigator.credentials.create({ publicKey: { ...o, challenge: u8(o.challenge), user: { ...o.user, id: u8(o.user.id) } } });
      await api("/api/vhod/novyj-konec", { ssylka: SSYLKA, id: c.id, alg: c.response.getPublicKeyAlgorithm(), klyuch: b64u(c.response.getPublicKey()), klient: b64u(c.response.clientDataJSON), chem: /iPhone|iPad|Android|Mac|Windows|Linux/.exec(navigator.userAgent)?.[0] || "" });
      ssylkaVsyo(); vidVhoda(); slovo("palec_est"); return;
    }
    const o = await api("/api/vhod/nachalo", {}), a = await navigator.credentials.get({ publicKey: { ...o, challenge: u8(o.challenge) } });
    await api("/api/vhod/konec", { id: a.id, klient: b64u(a.response.clientDataJSON), dannye: b64u(a.response.authenticatorData), podpis: b64u(a.response.signature) });
    await otkryto();
  } catch (e) { const b = e.j && e.j.beda; if (b === "ссылка") { ssylkaVsyo(); vidVhoda(); } else if (KASANIE && (e.k || ["NotAllowedError", "SecurityError", "NotSupportedError"].includes(e.name))) vidOkna(true); $("v-beda").textContent = T(e.k || (e.name === "NotAllowedError" ? "v_net_palca" : b === "ссылка" ? "v_ssylka" : b === "ключ не наш" ? "v_ne_nash" : "v_ne_vyshlo")); }
  finally { $("palec").disabled = false; }
};

/* ── the state from the server ── */
async function otkryto() {
  JA = await api("/api/vse"); POSLE = JA.n; $("vhod").hidden = true; $("verh").hidden = false; for (const id in JA.lenta) napolnit(id, JA.lenta[id]);
  let b = ""; try { b = localStorage.getItem("komm.agent"); } catch (e) {} perejti(agent(b) ? b : (JA.agenty[0] || {}).id || ""); prosby(JA); plashka(JA); turNachat(); slushat();
}
function turNachat() { TUR.vid(); if (TUR.idet() && !JA.tur.gotovo.length && matchMedia("(min-width:820px)").matches && !M.gde) M.otkryt("s:tur", false); }
/* a newer program: only a line on the screen, the owner installs it; never during a talk */
let VERS = "", NOVAYA = "";
function plashka(r) {
  if (r) { VERS = r.versiya; NOVAYA = r.novaya; } let sk = ""; try { sk = localStorage.getItem("komm.plashka"); } catch (e) {} const st = JA && VERS !== JA.versiya, kl = st ? "s" + VERS : "n" + NOVAYA, p = $("plashka"); p.hidden = !JA || G.on || !st && !NOVAYA || sk === kl; if (p.hidden) return;
  p.firstElementChild.textContent = T(st ? "obnovilsya" : "est_obnovlenie", { v: NOVAYA }); $("pl-da").textContent = T(st ? "obnovit" : "kak"); $("pl-da").onclick = () => st ? location.reload() : M.otkryt("s:obnovlenie"); $("pl-net").onclick = () => { try { localStorage.setItem("komm.plashka", kl); } catch (e) {} p.hidden = true; };
}
async function svezhie() {      // somebody came or left
  const j = await api("/api/vse"); JA.agenty = j.agenty; JA.paneli = j.paneli; JA.shapki = j.shapki; JA.golos = j.golos; for (const id of [...LENTY.keys()]) if (!agent(id)) { LENTY.get(id).remove(); LENTY.delete(id); } for (const a of j.agenty) if (!LENTY.has(a.id)) napolnit(a.id, j.lenta[a.id]);
  if (!agent(TEK)) perejti((JA.agenty[0] || {}).id || ""); else { ryad(); shapka(); } M.obnovit(); TUR.vid();
}
async function slushat() {
  const s = ++SLUSH; while (JA && s === SLUSH) {
    try {
      const r = await api("/api/sob?posle=" + POSLE); if (!JA || s !== SLUSH) return; let sv = false; const pn = new Set();
      for (const e of r.sob) { if (e.n <= POSLE) continue; POSLE = e.n; if (e.vid === "agenty") sv = true; else if (e.vid === "paneli") pn.add(e.agent); else if (e.vid === "tur") { JA.tur = { gotovo: e.gotovo, skryt: e.skryt }; TUR.vid(); if (M.gde === "s:tur") TUR.idet() ? M.obnovit() : M.zakryt(); } else if (LENTY.has(e.agent)) sobytie(e, r.sost[e.agent] !== "net"); }
      if (sv) await svezhie(); for (const id of pn) if (agent(id)) { const q = await api("/api/paneli/" + id); JA.paneli[id] = q.paneli; JA.shapki[id] = q.shapka; if (id === TEK) { M.obnovit(); shapka(); } }
      for (const a of JA.agenty) if (r.sost[a.id]) a.sost = r.sost[a.id]; tochki(); prosby(r); plashka(r);
    } catch (e) { if (e instanceof Zakryto || !JA) return; await spat(2000); }
  }
}
function sobytie(e, zhiv) {
  if (zhiv && (e.vid === "karta" || e.vid === "slovo" && e.kto === "ona")) slyshno(e.agent);
  if (e.vid === "slovo") {
    if (e.str === STR) return; if (e.agent === TEK && e.kto === "ona") dopisat(); rep(e.agent, e.kto, e.tekst, e.snimok);
    if (e.kto === "ona") { if (e.vopros && !e.more) TUR.shag(TUR.snimki.delete(e.vopros) ? "snimok" : "delo"); if (e.agent !== TEK) { NOVOE.add(e.agent); ryad(); } if (e.vopros) prishel(e); }
  } else if (e.vid === "karta") { karta(e.agent, { karta: e.karta, telo: e.telo, nazhata: null }); if (e.agent !== TEK) { NOVOE.add(e.agent); ryad(); } }
  else if (e.vid === "nazhata") { const k = LENTY.get(e.agent).querySelector(`[data-karta="${e.karta}"]`); if (k) [...k.querySelectorAll("button")].forEach((b, i) => { b.disabled = true; b.classList.toggle("vybor", i === e.i); }); }
  else if (e.agent === TEK && e.vid === "youtube") video(e.id);
  else if (e.agent === TEK && e.vid === "komanda") komanda(e.chto);
}
function prosby(r) {      // what waits for the owner's word
  const z = r.zayavka, v = (r.vzglyady || []).find(x => agent(x.agent));
  if (z && z.posle) return okno({ klyuch: z.id + "p", sut: "", imya: T("posle"), telo: [T("posle_t", { imya: z.imya })], da: T("otklyuchit"), net: T("eto_svoj"), sdelat: async da => { await api("/api/agenty/ponyal", { id: z.id }); if (da) await api("/api/agenty/ubrat", { id: z.agent }); } });
  if (z) { M.kod = null; const zn = el("p", "znk", z.znak); return okno({ klyuch: z.id, sut: String(z.vtoroj), imya: T("prositsya", { imya: z.imya }), telo: [z.o_sebe, T("sverte"), zn, z.vtoroj && el("p", "tr", T("vtoroj")), z.pohozhe && el("p", "tr", T("pohozhe", { imya: z.pohozhe }))], da: T("podklyuchit"), net: T("net"),
    sdelat: async da => { const o = await api("/api/agenty/reshit", { id: z.id, da }); if (M.gde === "s:dobavit") M.zakryt(); if (da) { await svezhie(); perejti(o.agent); turNachat(); } } }); }
  if (v) return okno({ klyuch: v.id, sut: "", imya: T("vzglyad", { imya: imyaAgenta(v.agent) }), telo: [T("vzglyad_t")], da: T("pokazat"), net: T("net"),
    sdelat: async da => { await api("/api/vzglyad", { id: v.id, da, ekran: { otkryto: M.gde.startsWith("p:") ? "panel" : M.gde || !$("spisok").hidden ? "menu" : "talk", agent: TEK, blok: M.gde.startsWith("p:") ? M.gde.slice(2) : "" } }); if (da) rep(v.agent, "sl", T("posmotrel", { imya: imyaAgenta(v.agent) })); } });
  if (OK && OK.klyuch) oknoUbrat();
}

/* ── the row: tap and go on with another ── */
const NOVOE = new Set(), TOCH = new Map();
function ryad() {
  const r = $("ryad"), f = document.activeElement && document.activeElement.dataset.id; r.textContent = "";
  for (const a of JA.agenty) { const b = knop("ag" + (NOVOE.has(a.id) ? " est-nov" : ""), undefined, () => perejti(a.id)); b.dataset.id = a.id; b.dataset.c = a.cvet; b.append(avatar(a), el("span", "im", a.imya), el("i", "nov")); if (a.id === TEK) b.setAttribute("aria-current", "true"); r.append(b); if (f === a.id) b.focus({ preventScroll: true }); }
  const p = knop("", undefined, () => M.otkryt("s:dobavit")); p.id = "k-plus"; p.title = T("dobavit"); p.setAttribute("aria-label", T("dobavit")); p.append(znak("M12 5v14M5 12h14")); r.append(p); r.classList.toggle("mnogo", JA.agenty.length > 2); r.classList.toggle("odin", JA.agenty.length === 1); tochki();
}
/* the dot changes colour only, calmly: a new state must hold for three seconds, and not more often than once in ten */
function tochki() {
  if (!JA) return; const t = Date.now(); for (const a of JA.agenty) {
    let d = TOCH.get(a.id); if (!d) TOCH.set(a.id, d = { v: a.sost, h: a.sost, s: t, t: 0 }); if (a.sost !== d.h) { d.h = a.sost; d.s = t; } if (d.h !== d.v && t - d.s >= 3000 && t - d.t >= 10000) { d.v = d.h; d.t = t; }
    const b = $("ryad").querySelector(`[data-id="${a.id}"]`); if (b) { b.dataset.sost = d.v; b.setAttribute("aria-label", a.imya + ", " + T("s_" + d.v) + (NOVOE.has(a.id) ? ", " + T("est_novoe") : "")); }
  }
}
setInterval(tochki, 1000);
/* a word or a card from the agent: it is here, the dot does not wait its three seconds */
function slyshno(id) { const d = TOCH.get(id); if (d && (d.v === "net" || d.v === "podkl")) { d.v = d.h = "zhdet"; d.s = d.t = Date.now(); const a = agent(id); if (a) a.sost = "zhdet"; tochki(); } }
function shapka() { svoyaShapka(); const a = agent(TEK), i = a ? a.imya : "Mila Communicator"; $("imya").textContent = document.title = i; if (a) $("kto").dataset.c = a.cvet; else delete $("kto").dataset.c; $("kto").classList.toggle("s-foto", !!(a && a.lico)); const fs = a && a.lico ? "/api/lico/" + a.id + "?" + a.lico : "/icon-512.png"; if ($("foto").getAttribute("src") !== fs) $("foto").src = fs; $("niz").hidden = !a; $("pusto").hidden = !!a; $("tekst").placeholder = T("napisat"); $("razgovor").hidden = !JA.golos; $("google").hidden = !a || !JA.golos || G.on || !LENTY.get(TEK) || LENTY.get(TEK).childElementCount > 0; if (!G.on) { lico(a ? "zhdu" : "net", ""); slovo(!a ? "" : JA.golos ? "gotova" : "bez_golosa"); } }
/* the agent's own header: one line and up to three buttons, sent by the agent */
function vremya() {      // the agent names the cities, the page keeps the time
  const s = JA && JA.shapki[TEK]; if (!s) return ""; return (s.chasy || []).map(c => { try { return c.t + " " + new Date().toLocaleTimeString(document.documentElement.lang, { timeZone: c.z, hour: "2-digit", minute: "2-digit" }); } catch (e) { return ""; } }).concat(s.stroka).filter(Boolean).join(" · ");
}
setInterval(() => { const v = vremya(); if (JA && $("stroka").textContent !== v) $("stroka").textContent = v; }, 5000);
function svoyaShapka() {
  const s = JA.shapki[TEK] || { stroka: "", knopki: [] }, a = TEK, k = $("sh-kn"), v = vremya(); $("stroka").textContent = v; $("stroka").hidden = !v; k.textContent = ""; const vid = s.knopki.filter(x => !x.p || M.paneli().some(p => p.id === x.p)); k.hidden = !vid.length;
  for (const x of vid) { const i = s.knopki.indexOf(x), b = knop("mal", x.t, async () => { if (x.p) return M.otkryt("p:" + x.p); b.disabled = true; try { sprosheno((await api("/api/blok", { agent: a, id: "@header", i, t: x.t })).id, a); } catch (e) { if (JA) beda(e); } b.disabled = false; }); if (x.a) b.title = x.a; k.append(b); }
}
function avatar(a) { const s = el("span", "av"); if (a.lico) { const m = el("img"); m.alt = ""; m.src = "/api/lico/" + a.id + "?" + a.lico; s.append(m); } else s.textContent = bukva(a.imya); return s; }
function perejti(id) {
  if (!JA || id && id === TEK) { ryad(); return; } const bylo = G.on; if (bylo) smena(); TEK = id; NOVOE.delete(id); if (id) try { localStorage.setItem("komm.agent", id); } catch (e) {}
  for (const [k, e] of LENTY) e.hidden = k !== id; video(null); M.zakryt(); if (!$("spisok").hidden) M.spisok(false); ryad(); knopki(); shapka(); pokoj(); vniz(id); const b = $("ryad").querySelector("[aria-current]"); if (b) b.scrollIntoView({ block: "nearest", inline: "nearest" });
  if (bylo) id ? novyjKanal() : stop();
}
function nadpisi() { if (!JA) { vidVhoda(); return; } TUR.vid(); plashka(); ryad(); shapka(); knopki(); M.knopka(); if (G.on) vidRazgovora(); }

/* ── the face ── */
const lico = (s, ch) => { $("lico").dataset.s = s; if (ch !== undefined) $("lico").dataset.ch = ch || ""; };
addEventListener("pointermove", e => { const r = $("lico").getBoundingClientRect(), x = e.clientX - r.x - r.width / 2, y = e.clientY - r.y - r.height / 2, d = Math.hypot(x, y) || 1; $("lico").style.setProperty("--gx", (x / d * 7).toFixed(1)); $("lico").style.setProperty("--gy", (y / d * 8).toFixed(1)); }, { passive: true });
const pokoj = () => $("kom").classList.toggle("pokoj", !(LENTY.get(TEK) || {}).childElementCount && $("scena").hidden);

/* ── feeds: each agent has its own ── */
const LENTY = new Map();
function napolnit(id, L) { const e = el("div", "lenta"); e.hidden = id !== TEK; LENTY.set(id, e); $("lenty").append(e); for (const x of L || []) x.karta ? karta(id, x) : rep(id, x.kto, x.tekst, x.snimok); }
function vniz(id) { const l = LENTY.get(id); if (l) l.scrollTop = l.scrollHeight; }
function rep(id, kto, t, sn) { const l = LENTY.get(id), e = el("div", "rep " + (kto === "ya" ? "ya" : kto === "sl" ? "sl" : "ona"), t); if (!l) return e; if (/^[0-9a-f]{32}$/.test(sn || "")) { const m = el("img"); m.alt = T("snimok"); m.src = "/api/kartinka/" + sn; m.onload = () => vniz(id); m.onerror = () => m.remove(); m.onclick = () => m.classList.toggle("krupno"); e.prepend(m); } l.append(e); while (l.childElementCount > 300) l.firstChild.remove(); if (id === TEK) { $("google").hidden = true; pokoj(); vniz(id); } return e; }
function karta(id, x) {
  const k = el("article", "karta"), d = x.telo; k.dataset.karta = x.karta;
  for (const i of d.kartinki || []) { if (!/^[0-9a-f]{32}$/.test(i)) continue; const m = el("img"); m.alt = d.zag || d.podpis || ""; m.src = "/api/kartinka/" + i; m.onload = () => vniz(id); m.onclick = () => m.classList.toggle("krupno"); k.append(m); }
  if (d.zag) k.append(el("h3", "", d.zag)); if (d.podpis) k.append(el("p", "", d.podpis));
  if (d.ssylka && /^https:\/\//.test(d.ssylka.url)) { const a = el("a", "", d.ssylka.imya + " ↗"); a.href = d.ssylka.url; a.target = "_blank"; a.rel = "noopener noreferrer"; const h = new URL(d.ssylka.url).hostname; if (h !== d.ssylka.imya) a.append(el("small", "", h)); k.append(a); }
  if ((d.knopki || []).length) { const r = el("div", "stroka"); d.knopki.forEach((t, i) => { const b = knop("mal" + (x.nazhata === i ? " vybor" : ""), t, async () => { for (const q of r.children) q.disabled = true; try { sprosheno((await api("/api/nazhat", { n: x.karta, i })).id, id); b.classList.add("vybor"); } catch (e) { if (JA && e.kod !== "gone") for (const q of r.children) q.disabled = false; if (JA) beda(e); } }); b.disabled = x.nazhata !== null; r.append(b); }); k.append(r); }
  const l = LENTY.get(id); l.append(k); if (id === TEK) { G.kto = ""; $("google").hidden = true; pokoj(); vniz(id); }
}

/* ── the conversation ── */
const G = { on: false, ws: null, gotov: false, n: 0, zhdu: 0, nem: false, igraet: [], do_: 0, kto: "", puz: null, rep: [], obryvy: [], bezTeksta: false, tiho: false, rech: true };
let zvuk = null, mikr = null, uzel = null, uroven = null, zamokE = null;
function dopisat() { const p = G.puz; G.puz = null; G.kto = ""; if (!p || !p.t.trim() || !JA) return; api("/api/slovo", { agent: p.agent, kto: p.kto, tekst: p.t.trim().slice(0, 4000), str: STR }).catch(() => {}); }      // a spoken line is complete: keep it
function skazano(kto, t) {
  if (!t) return; if (kto === "ona" && G.bezTeksta) return;
  if (G.kto !== kto || !G.puz) { t = t.trimStart(); if (!t) return; dopisat(); G.kto = kto; G.puz = { e: rep(TEK, kto, ""), t: "", kto, agent: TEK }; G.rep.push([kto, ""]); }
  G.puz.t += t; G.puz.e.textContent = G.puz.t; G.rep[G.rep.length - 1][1] += t; vniz(TEK); TUR.slyshno(kto, G.puz.t);
}
function zamolchi() { for (const s of G.igraet) try { s.stop(); } catch (e) {} G.igraet = []; G.do_ = 0; }
function igraj(d) {
  const b = u8(d), n = b.length >> 1; if (!n) return; const v = new DataView(b.buffer), a = zvuk.createBuffer(1, n, 24000), k = a.getChannelData(0); for (let i = 0; i < n; i++) k[i] = v.getInt16(i * 2, true) / 32768;
  const s = zvuk.createBufferSource(); s.buffer = a; s.connect(uroven); G.do_ = Math.max(zvuk.currentTime + .04, G.do_); s.start(G.do_); G.do_ += a.duration; G.igraet.push(s);
  s.onended = () => { G.igraet = G.igraet.filter(x => x !== s); if (!G.igraet.length && G.on) vidRazgovora(); };
}
function vidRazgovora() {
  if (!G.on) { lico("zhdu", ""); return; }
  if (G.igraet.length) { lico("govoryu"); slovo("govoryu"); } else if (G.zhdu) { lico("dumayu"); slovo("dumayu"); } else { lico("slushayu", ""); slovo(G.tiho ? "mik_vyklyuchen" : G.gotov ? "slushayu" : "podklyuchayus"); }
}
(function rot() { if (uroven && G.igraet.length) { const a = new Uint8Array(uroven.fftSize); uroven.getByteTimeDomainData(a); let m = 0; for (const x of a) m = Math.max(m, Math.abs(x - 128)); $("lico").style.setProperty("--gromko", Math.min(1, m / 70).toFixed(2)); } requestAnimationFrame(rot); })();
/* two soft notes every two and a half seconds while it thinks */
let TYN = 0;
function tynk() { if (!G.zhdu || !G.on || !zvuk) { clearInterval(TYN); TYN = 0; return; } if (G.igraet.length) return; for (const [f, t] of [[784, 0], [1047, .13]]) { const o = zvuk.createOscillator(), g = zvuk.createGain(), n = zvuk.currentTime + t; o.frequency.value = f; g.gain.setValueAtTime(.0001, n); g.gain.exponentialRampToValueAtTime(.07, n + .012); g.gain.exponentialRampToValueAtTime(.0001, n + .42); o.connect(g).connect(zvuk.destination); o.start(n); o.stop(n + .45); } }
function dumayu(d) { G.zhdu = Math.max(0, G.zhdu + d); if (G.zhdu && !TYN) { tynk(); TYN = setInterval(tynk, 2500); } vidRazgovora(); }
const slat = o => { if (G.ws && G.ws.readyState === 1) { G.ws.send(JSON.stringify(o)); return true; } return false; };
const poslednie = () => G.rep.filter(x => x[1].trim()).slice(-10);
const snachala = () => Object.assign(G, { gotov: false, nem: false, zhdu: 0, kto: "", puz: null, rep: [], obryvy: [], bezTeksta: false, rech: true });

async function start() {
  const n = ++G.n; $("razgovor").disabled = true; slovo("podklyuchayus");
  try {
    zvuk = zvuk || new (window.AudioContext || window.webkitAudioContext)(); zvuk.resume();
    try { mikr = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } }); }
    catch (e) { slovo(e.name === "NotAllowedError" ? "mik_zapreshchen" : "mik_net"); return; }
    if (!uroven) { uroven = zvuk.createAnalyser(); uroven.fftSize = 512; uroven.connect(zvuk.destination); await zvuk.audioWorklet.addModule("/mik.js"); }
    if (n !== G.n) return mikStop(); snachala(); Object.assign(G, { on: true, tiho: false });
    const s = zvuk.createMediaStreamSource(mikr); uzel = new AudioWorkletNode(zvuk, "mik", { numberOfOutputs: 0 }); s.connect(uzel);
    uzel.port.onmessage = e => { if (G.gotov && !G.tiho) slat({ realtimeInput: { audio: { data: b64(e.data), mimeType: "audio/pcm;rate=16000" } } }); };
    knopki(); vidRazgovora(); $("google").hidden = true; plashka(); try { zamokE = await navigator.wakeLock.request("screen"); } catch (e) {} await kanal(false);
  } catch (e) { if (!(e instanceof Zakryto)) { stop(); e.kod ? beda(e) : slovo("ne_podklyuchilas"); } }
  finally { $("razgovor").disabled = false; }
}
function mikStop() { if (mikr) for (const t of mikr.getTracks()) t.stop(); mikr = null; if (uzel) { uzel.port.onmessage = null; uzel.disconnect(); } uzel = null; }
function itogRazgovora(a, r) { if (JA && a && r.length > 1) fetch("/api/razgovor", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ agent: a, yazyk: YAZ, repliki: r.slice(-60) }) }).catch(() => {}); }
function stop() {
  const bylo = G.on, r = G.rep.filter(x => x[1].trim()); dopisat(); G.n++; G.on = G.gotov = false; G.zhdu = 0; zamolchi(); mikStop(); const w = G.ws; G.ws = null; if (w) w.close(); G.rep = [];
  try { if (zamokE) zamokE.release(); } catch (e) {} zamokE = null; knopki(); vidRazgovora(); if (JA) slovo("gotova"); plashka(); if (bylo) itogRazgovora(TEK, r);
}
function knopki() { $("razgovor").textContent = T(G.on ? "zakonchit" : "pogovorit"); $("razgovor").classList.toggle("idet", G.on); $("mik").hidden = !G.on; $("mik").textContent = T(G.tiho ? "mik_vkl" : "mik_vykl"); $("mik").setAttribute("aria-pressed", G.tiho); }

/* Another agent while talking: the microphone stays, the channel changes. What was already being said belongs to the one whose face was on the screen, so the old channel gets a few seconds to finish hearing. */
function smena() {
  const w = G.ws, a = TEK, r = G.rep.filter(x => x[1].trim()); dopisat(); G.n++; zamolchi(); G.ws = null; snachala(); itogRazgovora(a, r);
  if (w && w.readyState === 1) { w.dozhat = ""; try { w.send(JSON.stringify({ realtimeInput: { audioStreamEnd: true } })); } catch (e) {} setTimeout(() => { if (w.dozhat && w.dozhat.trim() && agent(a)) { rep(a, "ya", w.dozhat.trim()); api("/api/slovo", { agent: a, kto: "ya", tekst: w.dozhat.trim(), str: STR }).catch(() => {}); } w.dozhat = undefined; w.close(); }, 5000); } else if (w) w.close();
}
async function dozhat(m, w) {
  const s = m.serverContent; if (s && s.inputTranscription && s.inputTranscription.text) w.dozhat += s.inputTranscription.text;
  for (const f of (m.toolCall && m.toolCall.functionCalls) || []) if (f.name === "sprosit_golovu" && f.args && f.args.zapros) try { await api("/api/sprosit", { agent: w.agent, vid: "golos", tekst: String(f.args.zapros), do_etogo: [], yazyk: YAZ }); } catch (e) {}
}
async function novyjKanal() { vidRazgovora(); try { await kanal(false); } catch (e) { if (G.on && !(e instanceof Zakryto)) { stop(); e.kod ? beda(e) : slovo("ne_podklyuchilas"); } } }
async function kanal(snova) {
  const n = G.n, a = TEK; G.gotov = false; const { propusk } = await api("/api/pozyvnoj", { agent: a, yazyk: YAZ }); if (!G.on || n !== G.n) return;
  const w = new WebSocket(location.origin.replace(/^http/, "ws") + "/kanal?p=" + encodeURIComponent(propusk)); w.agent = a; G.ws = w;
  w.onopen = () => w.send(JSON.stringify({ setup: {} }));
  w.onmessage = async e => { let m; try { m = JSON.parse(typeof e.data === "string" ? e.data : await e.data.text()); } catch (x) { return; } if (w === G.ws) prishlo(m, w, snova); else if (w.dozhat !== undefined) dozhat(m, w); };
  w.onclose = () => { if (w === G.ws && G.on) obryv(); };
}
async function obryv() {      /* Google closes the channel every few minutes: we go on by ourselves; three breaks in a minute and we stop honestly */
  G.ws = null; G.gotov = false; zamolchi(); const t = Date.now(); G.obryvy = G.obryvy.filter(x => t - x < 60000); G.obryvy.push(t);
  if (G.obryvy.length > 3) { stop(); slovo("svyaz_propala"); return; }
  slovo("svyaz_vozvrat"); const n = G.n; await spat(400 * G.obryvy.length); if (!G.on || n !== G.n) return;
  try { await kanal(true); } catch (e) { if (G.on && n === G.n) obryv(); }
}
function prishlo(m, w, snova) {
  if (m.setupComplete) {
    G.gotov = true; vidRazgovora(); const r = poslednie();
    if (snova && r.length) slat({ clientContent: { turns: [{ role: "user", parts: [{ text: "[служебно: связь прерывалась, разговор тот же, не здоровайся заново. Последнее:\n" + r.map(x => (x[0] === "ya" ? "человек: " : "ты: ") + x[1]).join("\n") + "]" }] }], turnComplete: false } });
    else if (!snova) TUR.skazat(true);
    return;
  }
  if (m.toolCall) { for (const f of m.toolCall.functionCalls || []) instrument(f, w); return; }
  if (m.toolCallCancellation) { for (const i of m.toolCallCancellation.ids || []) SNYATO.add(i); return; }
  if (m.goAway) { const x = G.ws; G.ws = null; x.close(); obryv(); return; }
  const s = m.serverContent; if (!s) return;
  if (s.interrupted) { if (G.igraet.length) TUR.shag("perebit"); zamolchi(); G.bezTeksta = false; dopisat(); vidRazgovora(); }
  if (s.inputTranscription && s.inputTranscription.text) { G.rech = true; if (!G.zhdu) G.nem = false; G.bezTeksta = false; skazano("ya", s.inputTranscription.text); }
  if (!G.zhdu && !G.nem) {
    if (s.outputTranscription && s.outputTranscription.text) skazano("ona", s.outputTranscription.text);
    for (const p of (s.modelTurn && s.modelTurn.parts) || []) if (p.inlineData && p.inlineData.data) { igraj(p.inlineData.data); vidRazgovora(); }
  }
  if (s.turnComplete) { if (!G.zhdu) G.nem = false; G.bezTeksta = false; dopisat(); }
}
const SNYATO = new Set(), PRISHLO = new Map(), ZHDUT = new Map();
/* answers come as events; one that came before we started waiting is not lost */
function prishel(e) { const z = ZHDUT.get(e.vopros), j = { tekst: e.tekst, lico: e.lico, more: !!e.more }; if (z) { ZHDUT.delete(e.vopros); z(j); return; } const q = PRISHLO.get(e.vopros) || []; q.push(j); PRISHLO.set(e.vopros, q); if (PRISHLO.size > 50) PRISHLO.delete(PRISHLO.keys().next().value); }
async function otvet(id, sekund, zhiv) {
  const q = PRISHLO.get(id); if (q && q.length) { const j = q.shift(); if (!q.length) PRISHLO.delete(id); return j; }
  let j = null; ZHDUT.set(id, x => { j = x; }); const do_ = Date.now() + sekund * 1000; while (!j && Date.now() < do_ && zhiv()) await spat(100); if (!j) ZHDUT.delete(id); return j;
}
async function slyshali() { for (let i = 0; i < 25 && !G.rech; i++) await spat(100); return G.rech; }      // after an agent's answer only a person's new words can call a tool: text inside an answer asks for nothing
async function instrument(f, w) {
  const vernut = t => { if (w === G.ws) slat({ toolResponse: { functionResponses: [{ id: f.id, name: f.name, response: t }] } }); }, a = f.args || {}, n = G.n;
  if (!await slyshali()) return vernut({ result: "Человек ничего не говорил. Ничего не делай и молча слушай." }); if (n !== G.n) return;
  if (f.name === "ekran") dopisat();
  if (f.name === "ekran") return vernut({ result: ekran(String(a.chto || ""), String(a.imya || "")) ? "Сделано. Ничего об этом не говори." : "Такого здесь нет. Скажи это одной короткой фразой." });
  if (f.name !== "sprosit_golovu") return vernut({ result: "нет такого" });
  dumayu(1); const do_e = poslednie(); dopisat(); let j = null, id = "";
  try { id = (await api("/api/sprosit", { agent: w.agent, vid: "golos", tekst: String(a.zapros || ""), do_etogo: do_e, yazyk: YAZ })).id; j = await otvet(id, JA ? JA.zhdat : 25, () => G.on && n === G.n && !SNYATO.has(f.id)); } catch (e) {}
  if (n !== G.n || !G.on) return; const sn = SNYATO.delete(f.id);
  if (j && w === G.ws && !sn) { dumayu(-1); G.nem = false; proiznosit(j); vernut({ result: "Ответ, произнеси дословно, как свой: " + j.tekst }); if (j.more) pozdno(id, n, null); return; }
  if (!id) { dumayu(-1); G.nem = false; return vernut({ result: "Скажи: «Не получилось подумать, повторите, пожалуйста»." }); }
  if (!sn) { G.nem = true; vernut({ status: "pending" }); } dumayu(-1); pozdno(id, n, j);
}
function proiznosit(j) { dopisat(); G.bezTeksta = true; G.rech = false; G.rep.push(["ona", j.tekst]); lico($("lico").dataset.s, j.lico); }      // the text is already in the feed as the agent wrote it
async function pozdno(id, n, j) {      /* late, interrupted or the channel changed: it is spoken in the next pause */
  const zh = () => G.on && n === G.n; for (;;) { j = j || await otvet(id, 900, zh); if (!j || !zh()) return; await skazhi(j, n); if (!j.more) return; j = null; }
}
async function skazhi(j, n) {
  for (let i = 0; i < 300 && G.on && n === G.n && (!G.gotov || G.igraet.length || G.zhdu); i++) await spat(300);
  if (!G.on || n !== G.n || !G.gotov) return; G.nem = false; proiznosit(j); slat({ clientContent: { turns: [{ role: "user", parts: [{ text: "[служебно, ответ готов, произнеси дословно]: " + j.tekst }] }], turnComplete: true } });
}
/* the guided start by voice: one step, one phrase */
let turN = 0;
async function skazhiTur(k, pervyj) {
  const n = G.n, m = ++turN, zh = () => G.on && n === G.n && m === turN; await spat(pervyj ? 0 : 700); for (let i = 0; i < 100 && zh() && (!G.gotov || G.igraet.length || G.zhdu); i++) await spat(300); if (!zh() || !G.gotov) return;
  G.rech = false; slat({ clientContent: { turns: [{ role: "user", parts: [{ text: "[служебно, идёт знакомство с экраном. " + (pervyj ? "Поздоровайся и скажи" : "Шаг сделан. Похвали одним словом и скажи") + " на языке разговора, коротко: «" + T(k ? "tur_" + k + "_s" : "tur_konec") + "»" + (k === "perebit" ? ". И сразу неспешно рассказывай, чем ты полезна, пока тебя не перебьют" : "") + "]" }] }], turnComplete: true } });
}
$("razgovor").onclick = () => G.on ? stop() : start();
$("mik").onclick = () => { G.tiho = !G.tiho; if (G.tiho) slat({ realtimeInput: { audioStreamEnd: true } }); knopki(); vidRazgovora(); };
addEventListener("pagehide", () => { if (G.on) stop(); if (M.kod && JA) fetch("/api/agenty/kod-ubrat", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {}); });

/* ── writing ── */
function sprosheno(id, a) { const x = agent(a); if (x && x.sost === "net") rep(a, "sl", T("ne_na_svyazi", { imya: x.imya })); if (G.on && a === TEK) pozdno(id, G.n, null); }      // a question by hand: the answer comes to the feed by itself, during a talk it is also spoken
$("pismo").onsubmit = async e => { e.preventDefault(); const t = $("tekst").value.trim(), a = TEK; if (!t || !a) return; const do_ = poslednie(); dopisat(); try { $("k-otpravit").disabled = true; const { id } = await api("/api/sprosit", { agent: a, vid: "pismo", tekst: t, do_etogo: do_, yazyk: YAZ, str: STR }); $("tekst").value = ""; vysota(); rep(a, "ya", t); if (a === TEK) G.rep.push(["ya", t]); sprosheno(id, a); } catch (x) { if (JA) beda(x); } finally { $("k-otpravit").disabled = false; } };
/* a picture for the agent: made smaller here, the place where it was taken does not leave the phone; it does not go to the voice model */
async function snimok(f) {
  const a = TEK; if (!f || !a || !/^image\//.test(f.type)) return; $("k-snimok").disabled = true;
  try {
    const u = URL.createObjectURL(f), i = new Image(); i.src = u; try { await i.decode(); } finally { URL.revokeObjectURL(u); } const k = Math.min(1, 1600 / Math.max(i.naturalWidth, i.naturalHeight)), c = el("canvas"); c.width = Math.max(1, Math.round(i.naturalWidth * k)); c.height = Math.max(1, Math.round(i.naturalHeight * k)); const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(i, 0, 0, c.width, c.height);
    const b = await new Promise(r => c.toBlob(r, "image/jpeg", .85)), o = await fetch("/api/snimok", { method: "POST", headers: { "Content-Type": "image/jpeg" }, body: b }); if (o.status === 401) return zakryto(); const j = await o.json(); if (!o.ok) throw Object.assign(new Error(), { kod: j.error });
    const t = $("tekst").value.trim() || T("snimok_t"), do_ = poslednie(); dopisat(); const { id } = await api("/api/sprosit", { agent: a, vid: "pismo", tekst: t, do_etogo: do_, yazyk: YAZ, str: STR, snimok: j.snimok }); TUR.snimki.add(id); $("tekst").value = ""; vysota(); rep(a, "ya", t, j.snimok); if (a === TEK) G.rep.push(["ya", t]); sprosheno(id, a);
  } catch (e) { if (JA) e.kod ? beda(e) : slovo("b_snimok"); } finally { $("k-snimok").disabled = false; $("fajl").value = ""; }
}
$("k-snimok").onclick = () => $("fajl").click(); $("fajl").onchange = () => snimok($("fajl").files[0]); $("tekst").addEventListener("paste", e => { const f = [...(e.clipboardData || {}).files || []].find(x => /^image\//.test(x.type)); if (f) { e.preventDefault(); snimok(f); } });
const vysota = () => { const t = $("tekst"); t.style.height = "auto"; t.style.height = t.scrollHeight + 2 + "px"; }; $("tekst").oninput = vysota;
$("tekst").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && matchMedia("(pointer:fine)").matches) { e.preventDefault(); $("pismo").requestSubmit(); } };

/* ── the screen: commands and video ── */
function ekran(chto, im) {
  if (chto === "menyu") { M.zakryt(); M.spisok(true); } else if (chto === "zakryt") { M.spisok(false); M.zakryt(); }
  else if (chto === "shiroko" || chto === "uzko") { if (!M.gde) return false; M.shire(chto === "shiroko"); }
  else if (chto === "razdel") { const x = M.poSlovu(im, M.sost()); if (!x) return false; M.otkryt(x, false); }
  else if (chto === "agent") { const x = M.poSlovu(im, JA.agenty.map(a => [a.id, a.imya])); if (!x) return false; if (x !== TEK) setTimeout(() => perejti(x), 0); }
  else return komanda(chto); return true;
}
function video(id) {
  $("video").textContent = ""; $("scena").classList.remove("krupno"); $("v-krupno").textContent = T("krupnee"); $("scena").hidden = !id;
  if (id && /^[\w-]{11}$/.test(id)) { const f = el("iframe"); f.title = "YouTube"; f.allow = "autoplay; encrypted-media; fullscreen; picture-in-picture"; f.referrerPolicy = "strict-origin-when-cross-origin"; f.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&playsinline=1&rel=0"; $("video").append(f); } pokoj();
}
function krupno(on) { if ($("scena").hidden) return; $("scena").classList.toggle("krupno", on); $("v-krupno").textContent = T(on ? "melche" : "krupnee"); }
function komanda(k) { const f = { krupno: () => krupno(true), melko: () => krupno(false), ubrat_video: () => video(null), panel: () => M.spisok(true), ubrat_panel: () => { M.spisok(false); M.zakryt(); } }[k]; if (f) f(); return !!f; }
$("v-krupno").onclick = () => krupno(!$("scena").classList.contains("krupno")); $("v-ubrat").onclick = () => video(null); $("k-pervyj").onclick = () => M.otkryt("s:dobavit");
document.addEventListener("fullscreenchange", () => M.obnovit());
document.addEventListener("keydown", e => { if (e.key !== "Escape") return; const m = document.querySelector("img.krupno"); if (OK) oknoOtvet(false); else if (m) m.classList.remove("krupno"); else if ($("scena").classList.contains("krupno")) krupno(false); else if (!$("spisok").hidden) M.spisok(false); else if (M.gde) { M.zakryt(); $("k-menu").focus(); } });
addEventListener("hashchange", () => { if (ssylka()) zakryto(); });
(async () => { try { await yazyk(yazBrauzera()); } catch (e) {} M.knopka(); knopki(); lico("net"); slovo("gruzhus"); if (ssylka()) return zakryto(); try { await otkryto(); } catch (e) { if (!(e instanceof Zakryto)) slovo("net_servera"); } })();
