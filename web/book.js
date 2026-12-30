// The book on the page: what came in, what went out, what is left, and every line of it. All sums here match engine/ledger.py.
import { count, calm, enter, flash } from './motion.js';
const $ = i => document.getElementById(i), N = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
export const KINDS = { food: 'Food', move: 'Transport', home: 'Rent and home', bills: 'Bills', data: 'Data and airtime', family: 'Family and giving', health: 'Health', school: 'School', looks: 'Clothes and looks', tech: 'Phones and gadgets', fun: 'Fun', work: 'Work', other: 'Everything else' };
const iso = d => new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10), at = s => new Date(s + 'T12:00'), plus = (s, n) => { const d = at(s); d.setDate(d.getDate() + n); return iso(d); };
const short = (s, y) => at(s).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(y ? { year: 'numeric' } : {}) }), upper = s => s ? s[0].toUpperCase() + s.slice(1) : s;
let H, span = 'month', shown = 12, grown = '', seen = null; try { span = ['week', 'month', 'year', 'all'].includes(localStorage.span) ? localStorage.span : 'month'; } catch { }

// ---- Sums
const outs = g => g.out || [], add = l => l.reduce((a, x) => a + x.amount, 0);
export const base = g => g.base ?? (g.none ? 0 : g.have + (g.next || []).reduce((a, n) => a + n.have, 0));
export const left = g => base(g) + add(g.log) - add(outs(g));
export const aside = g => g.none ? 0 : Math.max(0, g.have + g.log.reduce((a, x) => a + x.car, 0) + (g.next || []).reduce((a, n) => a + n.have, 0) + g.log.slice(g.since || 0).reduce((a, x) => a + (x.more || 0), 0));
// Removes one line of what came in, and keeps everything that counts lines pointing at the right one
export function strike(g, x) {
  const i = g.log.indexOf(x); if (i < 0) return; if (g.lives) g.lives = g.lives.filter(y => y.id !== x.life); g.log = g.log.filter(y => y !== x); if ((g.since || 0) > i) g.since--;
  for (const h of [g, ...(g.next || [])]) if (h.lives) h.lives = h.lives.map(y => ({ ...y, n: Math.min(y.n > i ? y.n - 1 : y.n, g.log.length) }));
}
function range(now = iso(new Date())) { // [first day, last day, the same stretch one step back]
  const d = at(now), y = d.getFullYear(), m = d.getMonth();
  if (span === 'week') { const a = plus(now, -((d.getDay() + 6) % 7)); return [a, plus(a, 6), plus(a, -7), plus(a, -1), 'last week']; }
  if (span === 'month') return [iso(new Date(y, m, 1, 12)), iso(new Date(y, m + 1, 0, 12)), iso(new Date(y, m - 1, 1, 12)), iso(new Date(y, m, 0, 12)), 'last month'];
  if (span === 'year') return [`${y}-01-01`, `${y}-12-31`, `${y - 1}-01-01`, `${y - 1}-12-31`, 'last year'];
  return ['0000', '9999', null, null, ''];
}
const within = (l, a, b) => l.filter(x => x.t >= a && x.t <= b), early = (g, a, b) => g.earlier && a <= `${g.earlier.year}-01-01` && `${g.earlier.year}-01-01` <= b ? g.earlier.amount : 0;
function buckets(g) { // the stretches the chart draws, oldest first
  const now = iso(new Date()), [a, b] = range(now), d = at(now), y = d.getFullYear(), m = d.getMonth();
  if (span === 'week') return Array.from({ length: 7 }, (_, i) => { const t = plus(a, i); return [t, t, at(t).toLocaleDateString('en-GB', { weekday: 'short' }), at(t).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })]; });
  if (span === 'month') return [1, 8, 15, 22, 29].filter(n => n <= at(b).getDate()).map(n => { const s = a.slice(0, 8), z = n === 29 ? b : s + String(Math.min(n + 6, at(b).getDate())).padStart(2, '0'), f = s + String(n).padStart(2, '0'); return [f, z, f === z ? String(n) : `${n}–${+z.slice(8)}`, f === z ? short(f) : `${short(f)} to ${short(z)}`]; });
  const first = [...g.log, ...outs(g)].reduce((p, x) => x.t < p ? x.t : p, now), back = span === 'year' ? m : Math.min(11, (y - +first.slice(0, 4)) * 12 + m - (+first.slice(5, 7) - 1));
  return Array.from({ length: back + 1 }, (_, i) => { const s = new Date(y, m - back + i, 1, 12), e = new Date(y, m - back + i + 1, 0, 12); return [iso(s), iso(e), s.toLocaleDateString('en-GB', { month: 'short' }), s.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })]; });
}

// ---- Drawing it
export function init(hooks) {
  H = hooks;
  for (const b of $('spans').children) b.onclick = () => { span = b.dataset.s; try { localStorage.span = span; } catch { } show(H.get()); };
  $('linef').onchange = () => { shown = 12; list(H.get()); }; $('linemore').onclick = () => { shown += 40; list(H.get()); }; $('linecsv').onclick = save;
  $('fix').onclick = () => { const o = $('fixf').hidden; $('fixf').hidden = !o; $('fix').setAttribute('aria-expanded', o); if (o) $('fixv').focus(); };
  $('fixf').onsubmit = e => { e.preventDefault(); const v = H.cents('fixv'); if (!$('fixv').value.trim()) return $('fixv').focus(); const g = H.get(); g.base = v - (left(g) - base(g)); $('fixv').value = ''; $('fix').click(); H.changed(); };
  $('addo').onclick = () => { const o = $('addf').hidden; $('addf').hidden = !o; $('addo').setAttribute('aria-expanded', o); $('addo').textContent = o ? 'Close' : 'Add one by hand'; if (o) { $('addt').max = iso(new Date()); $('addt').value = iso(new Date()); $('addv').focus(); } };
  for (const r of document.getElementsByName('way')) r.onchange = way; $('addf').onsubmit = put;
}
const going = () => document.querySelector('[name=way]:checked').value;
const way = () => { const i = going() === 'in'; $('addwl').firstChild.textContent = i ? 'Who paid you, or what for (optional)' : 'What for'; $('addw').placeholder = i ? 'a client' : 'food'; };
async function put(e) {
  e.preventDefault(); const v = H.cents('addv'), w = $('addw').value.trim(), i = going() === 'in', note = (m, bad) => { $('addn').textContent = m; $('addn').classList.toggle('bad', !!bad); }; note('');
  if (!v) { note('Type how much it was.', true); return $('addv').focus(); } if (!$('addt').value || $('addt').value > iso(new Date())) return note('Pick today or a day before it.', true);
  const b = e.submitter || $('addf').querySelector('button'), code = $('addcur').value, day = $('addt').value === iso(new Date()) ? '' : ' on ' + short($('addt').value), was = JSON.stringify([H.get().log.length, outs(H.get()).length]); b.disabled = true;
  try { await H.tell(`I ${i ? 'got' : 'spent'} ${H.sign(code)}${H.pretty(v / 100)}${w ? (i ? ' from ' : ' on ') + w : ''}${day}`, { write: { way: i ? 'in' : 'out', amount: v, code, what: w, t: $('addt').value } }); } finally { b.disabled = false; }
  const g = H.get(); if (!g || JSON.stringify([g.log.length, outs(g).length]) === was) return note('That was not written down. The chat at the top says why.', true); $('addv').value = $('addw').value = ''; note('Written down.'); if (i && !g.none) $('chat').scrollIntoView({ block: 'center' }); else $('addv').focus();
}
export function show(g) {
  if (!g) return; const [a, b, c, d, before] = range(), i = within(g.log, a, b), o = within(outs(g), a, b), e = early(g, a, b), I = add(i) + e, O = add(o), L = left(g), m = H.money, when = { week: 'this week', month: 'this month', year: 'this year', all: 'so far' }[span], paid = i.filter(x => x.amount > 0);
  for (const x of $('spans').children) x.setAttribute('aria-pressed', x.dataset.s === span);
  for (const [k, v] of [['earned', I], ['spent', O], ['leftn', Math.max(0, L)]]) $(k).style.setProperty('--c', Math.max(6, m(v).length)); count($('earned'), 'earned', I, m); count($('spent'), 'spent', O, m); const was = (l, n) => { const p = c ? add(within(l, c, d)) : 0; return p ? `${m(p)} ${before}` : n; };
  $('earnedn').textContent = was(g.log, paid.length ? `${paid.length} payment${paid.length === 1 ? '' : 's'}` : `Nothing ${when} yet`); $('spentn').textContent = was(outs(g), o.length ? `${o.length} time${o.length === 1 ? '' : 's'}` : `Nothing ${when} yet`);
  const pot = aside(g), start = base(g); count($('leftn'), 'left', Math.max(0, L), m); $('left').classList.toggle('low', L < 0);
  $('leftt').textContent = L < 0 ? `You've spent ${m(-L)} more than you've told me about. Tell me how much you have right now and I'll count from there.` : pot && L >= pot ? `${m(pot)} of it is put aside for ${H.thing()}, so ${m(L - pot)} is for everything else.` : pot ? `That's less than the ${m(pot)} you put aside for ${H.thing()}, so some of that has been spent.` : start > 0 && g.none ? `This counts ${m(start)} you had before the first line.` : '';
  $('fix').textContent = L < 0 ? 'Set what I have' : 'Not right?'; const part = I ? Math.min(1, O / I) : O ? 1 : 0, n = Math.round(part * 10); $('ten').hidden = !I && !O;
  [...$('tens').children].forEach((x, k) => x.style.setProperty('--f', Math.max(0, Math.min(1, part * 10 - k)) * 100 + '%'));
  $('tent').textContent = !I ? `Nothing has come in ${when}, so this came out of what you already had.` : O > I ? `You've spent more than you earned ${when}.` : !O ? `None of what you earned ${when} is spent yet.` : part >= .995 ? `Everything you earned ${when} is spent.` : n === 0 ? `Less than 1 in every 10 you earned ${when} is spent.` : n === 10 ? `Nearly everything you earned ${when} is spent.` : `About ${n} in every 10 you earned ${when} ${n === 1 ? 'is' : 'are'} spent.`;
  chart(g); kinds(g, o, O); payers(g, paid, e); list(g);
}
function chart(g) {
  const W = buckets(g).map(([a, b, s, l]) => ({ s, l, in: add(within(g.log, a, b)), out: add(within(outs(g), a, b)) })), top = Math.max(...W.flatMap(w => [w.in, w.out])); $('charth').textContent = { week: 'Day by day', month: 'Through the month', year: 'Month by month', all: 'Month by month' }[span];
  $('chart').hidden = !top; $('chartno').hidden = !!top; if (!top) return; const tip = $('tip'), m = H.money, now = JSON.stringify(W), grow = now !== grown && !calm(); grown = now; $('bars').classList.toggle('grow', grow); const peak = k => W.reduce((p, w) => w[k] > p[k] ? w : p);
  $('bars').replaceChildren(...W.map((w, n) => {
    const c = N('div', 'wk'), p = N('div', 'pair'); c.style.setProperty('--n', n); c.tabIndex = 0; c.setAttribute('role', 'img'); c.setAttribute('aria-label', `${w.l}: earned ${m(w.in)}, spent ${m(w.out)}`);
    for (const [k, cl] of [['in', 'came'], ['out', 'went']]) { const b = N('i', cl); b.style.height = w[k] / top * 100 + '%'; if (w[k] && w === peak(k) && !(k === 'out' && w === peak('in'))) b.append(N('span', '', H.big(w[k]))); p.append(b); } c.append(p, N('small', '', w.s));
    const on = () => { tip.replaceChildren(N('b', '', w.l), N('span', '', `Earned ${m(w.in)}`), N('span', '', `Spent ${m(w.out)}`)); tip.hidden = false; const a = c.getBoundingClientRect(), o = $('chart').getBoundingClientRect(); tip.style.left = Math.max(0, Math.min(o.width - tip.offsetWidth, a.left - o.left + a.width / 2 - tip.offsetWidth / 2)) + 'px'; };
    c.onpointerenter = c.onfocus = on; c.onpointerleave = c.onblur = () => tip.hidden = true; return c;
  }));
}
function kinds(g, o, O) {
  const by = {}; for (const x of o) by[x.kind] = (by[x.kind] || 0) + x.amount; const l = Object.entries(by).sort((a, b) => b[1] - a[1]); $('kindno').hidden = !!l.length;
  $('kinds').replaceChildren(...l.map(([k, v]) => { const e = N('li'), b = N('button'), r = N('span', 'bar'), f = N('i'); b.type = 'button'; f.style.width = v / l[0][1] * 100 + '%'; r.append(f); b.append(N('span', 'kn', KINDS[k]), N('b', '', H.money(v)), r, N('small', '', `${Math.round(v / O * 100) || '<1'}%`)); b.title = `See every ${KINDS[k].toLowerCase()} line`; b.onclick = () => { $('linef').value = k; shown = 12; list(H.get()); $('lines').scrollIntoView({ behavior: calm() ? 'auto' : 'smooth' }); }; e.append(b); return e; }));
}
function payers(g, paid, e) {
  const by = new Map(), put = (k, v) => by.set(k, (by.get(k) || 0) + v); for (const x of paid) put(x.from ? upper(x.from) : x.via || 'No name given', x.amount); if (e) put('Earlier this year', e);
  const l = [...by].sort((a, b) => b[1] - a[1]); $('payno').hidden = !!l.length; $('payers').replaceChildren(...l.slice(0, 6).map(([k, v]) => { const x = N('li'); x.append(N('span', '', k), N('b', '', H.money(v))); return x; }), ...(l.length > 6 ? [N('li', 'soft', `and ${l.length - 6} more`)] : []));
}
const rows = (g, f) => [...(f && f !== 'in' ? [] : g.log.filter(x => x.amount > 0).map(x => ({ x, way: 'in' }))), ...(f === 'in' ? [] : outs(g).filter(x => !f || f === 'out' || x.kind === f).map(x => ({ x, way: 'out' })))].map((r, i) => ({ ...r, i })).sort((a, b) => b.x.t.localeCompare(a.x.t) || (b.x.at || 0) - (a.x.at || 0) || b.i - a.i);
const name = r => r.way === 'in' ? r.x.from ? /^sold /.test(r.x.from) ? upper(r.x.from) : `From ${r.x.from}` : r.x.via ? `Into ${r.x.via}` : 'Earned' : r.x.what ? upper(r.x.what) : r.x.kind === 'other' ? 'Spent' : KINDS[r.x.kind];
function list(g) {
  if (!g) return; const used = Object.keys(KINDS).filter(k => outs(g).some(x => x.kind === k)), f0 = $('linef').value; $('linef').replaceChildren(new Option('Everything', ''), new Option('Earned', 'in'), new Option('Spent', 'out'), ...used.map(k => new Option(KINDS[k], k))); $('linef').value = [...$('linef').options].some(o => o.value === f0) ? f0 : '';
  const f = $('linef').value, all = rows(g, f), ids = new Set(all.map(r => r.x.id).filter(Boolean)), total = f && all.length ? H.money(add(all.map(r => r.x))) : ''; $('linemore').hidden = all.length <= shown; $('linecsv').disabled = !all.length; $('linet').textContent = total ? `${all.length} line${all.length === 1 ? '' : 's'}, ${total} altogether` : '';
  $('linel').replaceChildren(...(all.length ? all.slice(0, shown).map(r => {
    const { x } = r, l = N('li'), d = N('div'), s = N('small', '', short(x.t, 1) + (x.paid ? ` · ${H.pretty(+x.paid.amount)} ${x.paid.code}` : '') + (r.way === 'in' && (x.car || 0) + (x.more || 0) > 0 ? ` · ${H.money(x.car + (x.more || 0))} put aside` : '')), z = N('div', 'amt2'), del = N('button', 'b link', 'Remove'); d.append(N('b', '', name(r)));
    if (r.way === 'out') { const k = N('select', 'kind'); k.setAttribute('aria-label', `What kind of spending is ${name(r)}?`); k.append(...Object.entries(KINDS).map(([v, t]) => new Option(t, v))); k.value = x.kind; k.onchange = () => { x.kind = k.value; H.changed(); }; s.append(' · ', k); }
    del.setAttribute('aria-label', `Remove ${name(r)}, ${H.money(x.amount)}`); del.onclick = () => { const p = (x.car || 0) + (x.more || 0); if (p > 0 && !confirm(`Remove this payment? The ${H.money(p)} you put aside from it is taken back too.`)) return; if (r.way === 'in') strike(g, x); else g.out = outs(g).filter(y => y !== x); H.changed(); };
    d.append(s); z.append(N('b', r.way, (r.way === 'in' ? '+' : '−') + H.money(x.amount)), del); l.append(d, z); if (seen && x.id && !seen.has(x.id)) setTimeout(() => flash(l)); return l;
  }) : [N('li', 'soft', f ? 'Nothing of that kind yet.' : 'Nothing yet. Say "I spent 3k on food" at the top, or add one by hand.')])); if (!f) seen = ids;
}
function save() {
  const g = H.get(), q = v => { v = String(v ?? ''); if (/^[=+\-@\t]/.test(v) && isNaN(v)) v = "'" + v; return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; }; // a name must never run as a formula
  const all = rows(g, $('linef').value), data = [['Date', 'Earned or spent', 'What or who', 'Kind', `Amount in ${g.code}`, 'Paid in'], ...all.map(r => [r.x.t, r.way === 'in' ? 'Earned' : 'Spent', r.way === 'in' ? r.x.from || r.x.via || '' : r.x.what, r.way === 'in' ? '' : KINDS[r.x.kind], r.x.amount / 100, r.x.paid ? `${r.x.paid.amount} ${r.x.paid.code}` : ''])];
  const a = N('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + data.map(r => r.map(q).join(',')).join('\r\n')], { type: 'text/csv' })); a.download = `tenpiece-${iso(new Date())}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4);
}
// Three stacks of ten: what came in, what went out and what is left. With no book yet it is only a drawing
export function stacks(S, g) {
  const all = g ? base(g) + add(g.log) : 0, k = g ? all > 0 ? [10, Math.round(Math.min(1, add(outs(g)) / all) * 10)] : [0, 0] : [10, 6]; k.push(k[0] - k[1]); const v = S('svg', { viewBox: '0 0 300 190', role: 'img', 'aria-label': 'What came in, what went out and what is left' }), L = [];
  ['#1f7a57', '#c77700', '#ffd21f'].forEach((c, i) => { for (let n = 0; n < 10; n++) { const r = S('g', { class: 'piece' }); r.append(S('rect', { x: 14 + i * 98, y: 141 - n * 14, width: 76, height: 11, rx: 2, fill: n < k[i] ? c : '#aab5b1', opacity: n < k[i] ? 1 : .35 })); v.append(r); L.push([r, 'translate(0px,0px)']); } v.append(S('text', { x: 52 + i * 98, y: 178, 'text-anchor': 'middle', style: 'font:600 19px Barlow,"Segoe UI",sans-serif;fill:#17211f' }, ['Earned', 'Spent', 'Left'][i])); });
  return [v, L];
}
export const fresh = () => { seen = null; grown = ''; shown = 12; $('linef').value = ''; $('fixf').hidden = true; $('addf').hidden = true; $('addo').textContent = 'Add one by hand'; };
