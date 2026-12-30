import { enter, coins, flash } from './motion.js';
// The agent, inside the page. It answers in plain words, and with a notification when someone forgets to move their savings.
const $ = i => document.getElementById(i), N = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const zone = () => Intl.DateTimeFormat().resolvedOptions().timeZone, light = g => ({ ...g, pic: null, ...(g.next ? { next: g.next.map(n => ({ ...n, pic: null })) } : {}) }), bare = g => JSON.stringify(light(g));
// Pictures never go to the server with a message. Each goal gets its own back, whatever order they come back in
const dressed = (g, old) => { const all = [old, ...(old.next || [])], pic = x => all.find(o => o.what === x.what)?.pic ?? null; return { ...g, pic: pic(g), ...(g.next ? { next: g.next.map(n => ({ ...n, pic: pic(n) })) } : {}) }; };
export { light };
// An amount this person might really type, in their own kind of money
const PAID = { NGN: 50000, KES: 8000, INR: 8000, GHS: 800, ZAR: 2000 };
export const like = (g, part = 8) => { let n = g.none ? (PAID[g.code] || 200) * 8 / part : (g.slow + g.good) / part / 100, p = 10 ** Math.floor(Math.log10(Math.max(n, 1))); n = Math.max(1, Math.round(n / p)) * p; return n >= 1e6 ? n / 1e6 + 'm' : n >= 1e3 ? n / 1e3 + 'k' : String(n); };
let H, lines = [], state = {}, busy = false, drawn = new WeakSet();
const keep = () => { if (!H.example()) try { localStorage.chat = JSON.stringify({ lines: lines.slice(-40), state }); } catch { } };
const hello = () => ({ text: `Tell me what you earn and what you spend, like "I got ${like(H.get())} from Ada and spent ${like(H.get(), 40)} on food", and I'll write it down.\n\nThen ask me anything about it.` });

export function init(hooks) {
  H = hooks;
  $('chatf').onsubmit = e => { e.preventDefault(); const t = $('chatt').value.trim(); if (t && !busy) { $('chatt').value = ''; ask({ text: t }, t); } };
  for (const [i, t] of [['tryland', 'I got '], ['tryspent', 'I spent '], ['trybuy', 'Can I buy ']]) $(i).onclick = () => { $('chatt').value = t; $('chatt').focus(); };
  for (const [i, t] of [['trywent', 'Where did my money go this month?'], ['tryleft', 'How much do I have left?'], ['tryfast', 'How can I get it sooner?']]) $(i).onclick = () => busy || ask({ text: t }, t); $('remind').onclick = remind; $('remindoff').onclick = off;
}
export function load() { lines = []; state = {}; if (!H.example()) try { const c = JSON.parse(localStorage.chat || 'null'); if (Array.isArray(c?.lines)) { lines = c.lines; state = c.state || {}; } } catch { } lines.forEach(x => drawn.add(x)); draw(); }
// For voice: sends the words and gives back what was answered
export async function speak(t) { if (busy || !H.get()) return ''; const n = lines.length; await ask({ text: t }, t); return lines.slice(Math.min(n + 1, lines.length - 1)).filter(x => !x.me).map(x => x.text).join('\n'); }
export const tap = (d, t) => busy || !H.get() || ask({ tap: d }, t, lines.findLast(x => x.buttons?.some(r => r.some(b => b.d === d))));
// The very first thing they say makes the book. Gives back what went wrong, if anything
export async function first(t, code) {
  if (busy) return 'One moment.'; let r, d; busy = true; try { r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ plan: null, code, text: t, zone: zone() }) }); d = await r.json(); } catch { r = null; } finally { busy = false; }
  if (!r?.ok || !d.plan) return d?.error || "I can't be reached just now. Check your internet and send that again."; state = d.state; lines = [{ me: true, text: t }, ...d.replies]; await H.use(d.plan); keep(); draw(); const w = d.replies.findLast(x => x.goal), c = d.replies.findLast(x => x.call); if (w) H.goal(w.goal); else if (c) H.ring(c.call); return '';
}
export const waiting = () => state.wait || [];
export const tell = (t, more) => busy || !H.get() || ask({ text: t, ...more }, t), working = () => busy;
export function reset() { if (!H.example()) try { localStorage.removeItem('chat'); } catch { } lines = []; state = {}; if (H.get()) draw(); }
export const redraw = () => { const l = $('talk').lastElementChild, x = lines.at(-1); if (l && x?.more != null) l.querySelector('svg')?.replaceWith(H.picture(x.more)); };

function draw() {
  const g = H.get(); if (!g) return; $('chatt').placeholder = `I spent ${like(g, 40)} on food`; $('tryfast').hidden = !!g.none; const all = lines.length ? lines : [hello()];
  const fresh = []; $('talk').replaceChildren(...all.map((x, i) => {
    const l = N('li', x.me ? 'me' : 'it'); if (x.more != null && i === all.length - 1) l.append(H.picture(x.more)); l.append(N('p', '', x.text));
    for (const row of x.buttons || []) { const r = N('div', 'row'); for (const b of row) { const e = N('button', 'b', b.t); e.type = 'button'; e.onclick = () => busy || ask({ tap: b.d }, b.t, x); r.append(e); } l.append(r); }
    if (x.call) { const r = N('div', 'row'), e = N('button', 'b ring', x.call.who.length > 1 ? 'Hear both of you' : 'Hear the call'); e.type = 'button'; e.onclick = () => H.ring(x.call, true); r.append(e); l.append(r); }
    if (lines.length && !drawn.has(x)) { drawn.add(x); fresh.push([l, x]); } return l;
  })); if (busy) { const w = N('li', 'it wait'); w.append(N('span', 'sr', 'Working it out…'), N('i'), N('i'), N('i')); $('talk').append(w); } const t = $('talk'), z = t.lastElementChild; t.scrollTop = Math.min(t.scrollHeight, z.offsetTop - t.offsetTop - 12);
  fresh.forEach(([l, x], i) => { enter(l, { x: x.me ? 24 : -24, y: 8, s: .96, d: 340, wait: i * 90 }); l.querySelectorAll('.row .b').forEach((b, k) => enter(b, { y: 10, d: 300, wait: 160 + i * 90 + k * 70 })); if (x.more > 0) setTimeout(() => coins(l.querySelector('svg'), 5), 200); });
}
async function ask(body, said, from) {
  const g = H.get(), sent = bare(g), old = from?.buttons; busy = true; if (from && !/^(part|swap):/.test(body.tap)) delete from.buttons; lines.push({ me: true, text: said }); draw();
  let r, d; try { r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...body, plan: JSON.parse(sent), state, zone: zone() }) }); d = await r.json(); } catch { r = null; }
  busy = false; if (H.get() !== g && bare(H.get()) !== sent) { // they changed the plan by hand meanwhile: their change wins
    if (!H.get()) return; if (from) from.buttons = old; lines.push({ text: 'Your book changed while I was answering, so I left it alone. Send that again.' }); keep(); return draw(); }
  if (!r?.ok || bare(H.get()) !== sent) { if (from) from.buttons = old; if (body.text && !$('chatt').value) $('chatt').value = body.text; lines.push({ text: r?.ok ? 'Your book changed while I was answering, so I left it alone. Send that again.' : r ? d?.error || 'Something went wrong on my side. Send that again.' : "I can't be reached just now. Check your internet and send that again." }); keep(); return draw(); }
  state = d.state; if (!d.plan) return H.restart(); lines.push(...d.replies); lines = lines.slice(-40);
  if (JSON.stringify(d.plan) !== sent) await H.use(dressed(d.plan, g)); keep(); draw(); const w = d.replies.findLast(x => x.goal); if (w) return H.goal(w.goal); const c = d.replies.findLast(x => x.call); if (c) H.ring(c.call);
}

// ---- Reminders
const can = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window, mine = async () => can() && (await navigator.serviceWorker.getRegistration('/'))?.pushManager.getSubscription();
let key = null; const note = m => $('remindt').textContent = m;
export async function reminders(me, r) {
  key = r?.push || key; const box = $('reminders'); box.hidden = H.example() || !key; if (box.hidden) return; const on = !!(me?.remind && await mine());
  $('remind').hidden = on || !can(); $('remindoff').hidden = !on;
  note(on ? 'Reminders are on in this browser.' : can() ? 'Get a notification when money lands in your wallets, or when you forget to write down what you spent.' : /iPhone|iPad/.test(navigator.userAgent) ? 'For reminders on iPhone, tap Share, then Add to Home Screen, and open Tenpiece from there. Sign in with Google first so your book comes with you.' : 'This browser cannot show reminders.');
  if (me) { const i = await fetch('/api/inbox', { method: 'POST' }).then(x => x.ok ? x.json() : null).catch(() => null); if (i?.replies.length) { lines.push(...i.replies); keep(); draw(); const c = i.replies.findLast(x => x.call); if (c) H.ring(c.call); } }
}
async function remind() {
  $('remind').disabled = true;
  try {
    if (await Notification.requestPermission() !== 'granted') return note("Notifications are blocked for this site. Allow them in your browser's site settings, then try again.");
    await navigator.serviceWorker.register('/sw.js'); const s = (await navigator.serviceWorker.ready).pushManager; await (await s.getSubscription())?.unsubscribe();
    const sub = await s.subscribe({ userVisibleOnly: true, applicationServerKey: key });
    if (await H.attach({ sub: sub.toJSON(), state, zone: zone() })) { lines.push({ text: "Reminders are on. If you forget to write something down, I'll send you a notification, at most one a day. If I'm watching your wallets, you'll also get one when money lands." }); keep(); draw(); } else await sub.unsubscribe();
  } catch (e) { console.warn(e); note('Reminders could not be switched on in this browser. Try again, or use another browser.'); } finally { $('remind').disabled = false; }
}
export async function quiet() { const s = await mine().catch(() => null); if (s) await s.unsubscribe().catch(() => { }); return s?.endpoint; }
async function off() { const e = await quiet(); await H.detach(e); }
