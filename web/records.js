// The wallet records: what came in, what went out and what is left, week by week and payment by payment.
import { count, calm } from './motion.js';
const $ = i => document.getElementById(i), N = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const KIND = { in: 'Came in', out: 'Went out', own: 'Between your wallets', swap: 'Swapped', other: 'Not new money' };
let H, book = null, shown = 15, grown = '';
const d8 = (s, y) => new Date(s.length > 10 ? s.slice(0, 16) : s + 'T00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(y ? { year: 'numeric' } : {}) });
const span = w => `${d8(w.start)} to ${w === book.weeks.at(-1) ? 'today' : d8(w.end)}`, money = v => v == null ? 'No rate' : H.money(v), coins = m => { const a = Math.abs(m.amount); return `${a >= 100 || /^USD/.test(m.coin) ? a.toLocaleString('en', { maximumFractionDigits: 2 }) : +a.toPrecision(4)} ${m.coin}`; };
export function init(hooks) { H = hooks; $('recw').onchange = () => { shown = 15; list(); }; $('recmore').onclick = () => { shown += 50; list(); }; $('reccsv').onclick = save; }
export async function load(any) {
  if (!any || H.example()) { $('records').hidden = true; book = null; return; }
  try { const r = await fetch('/api/records'); if (!r.ok) return; book = await r.json(); } catch { return; } draw();
}
function draw() {
  $('records').hidden = !book.wallets.length; if (!book.wallets.length) return; const w = book.weeks.at(-1), s = book.stats, ready = book.wallets.some(x => x.ready);
  $('recs').textContent = ready ? `Kept since ${d8(book.since, 1)}. Each payment keeps its value from the day it happened. Payments and fees under about $1 are left out.` : 'Checking what is in your wallets…';
  const tile = (k, v, n) => { const e = N('div'), b = N('b', '', typeof v === 'number' ? '' : v); if (typeof v === 'number') count(b, 'rec ' + k, v, money); e.append(N('span', '', k), b); if (n) e.append(N('small', '', n)); return e; };
  $('rect').replaceChildren(tile('In your wallets now', book.total == null ? '…' : book.total), tile('Came in this week', w.payments ? w.came ?? 'No rate' : 0, `${w.payments} payment${w.payments === 1 ? '' : 's'}`), tile('Went out this week', w.went ?? 'No rate'),
    ...(s.payments ? [tile('Average week', s.average ?? 'No rate', `over ${book.weeks.length} week${book.weeks.length === 1 ? '' : 's'}`), tile('Biggest payment', s.best.worth ?? 'No rate', `${s.best.name}, ${d8(s.best.day)}`), tile('Pays you most', s.top.name, `${money(s.top.worth)}, mostly ${s.coin.name}`)] : []));
  $('recnow').replaceChildren(...book.wallets.map(x => { const l = N('li'), d = N('div'); d.append(N('b', '', x.name), N('small', '', x.coins.map(c => `${coins(c)} on ${c.net}`).join(', ') || (x.ready ? 'Empty' : 'Checking…'))); l.append(d, N('b', '', x.ready ? money(x.coins.reduce((a, c) => a + (c.worth || 0), 0)) : '')); return l; }));
  chart(); $('recweeks').replaceChildren(...[...book.weeks].reverse().map(x => { const r = N('tr'); r.append(N('th', '', span(x)), N('td', '', money(x.came)), N('td', '', money(x.went)), N('td', '', x.left == null ? 'Not known' : money(x.left))); r.firstChild.scope = 'row'; return r; }));
  const was = $('recw').value; $('recw').replaceChildren(new Option('All wallets', ''), ...book.wallets.map(x => new Option(x.name, x.name))); $('recw').value = book.wallets.some(x => x.name === was) ? was : ''; list();
}
function chart() {
  const W = book.weeks.slice(-12), top = Math.max(...W.flatMap(w => [w.came || 0, w.went || 0])); $('recchart').hidden = !top; if (!top) return; const tip = $('rectip'), big = W.flatMap(w => [['came', w], ['went', w]]).reduce((a, b) => (b[1][b[0]] > a[1][a[0]] ? b : a));
  const now = JSON.stringify(W), grow = now !== grown && !calm(); grown = now; $('recbars').classList.toggle('grow', grow);
  $('recbars').replaceChildren(...W.map((w, n) => {
    const c = N('div', 'wk'); c.style.setProperty('--n', n); const p = N('div', 'pair'); c.tabIndex = 0; c.setAttribute('role', 'img'); const text = `${span(w)}: ${money(w.came)} came in, ${money(w.went)} went out` + (w.left == null ? '' : `, ${money(w.left)} left`); c.setAttribute('aria-label', text);
    for (const k of ['came', 'went']) { const b = N('i', k); b.style.height = (w[k] || 0) / top * 100 + '%'; if (big[0] === k && big[1] === w) b.append(N('span', '', H.big(w[k]))); p.append(b); } c.append(p, N('small', '', d8(w.start)));
    const on = () => { tip.replaceChildren(N('b', '', span(w)), N('span', '', `Came in ${money(w.came)}`), N('span', '', `Went out ${money(w.went)}`), ...(w.left == null ? [] : [N('span', '', `Left ${money(w.left)}`)])); tip.hidden = false; const a = c.getBoundingClientRect(), o = $('recchart').getBoundingClientRect(); tip.style.left = Math.max(0, Math.min(o.width - tip.offsetWidth, a.left - o.left + a.width / 2 - tip.offsetWidth / 2)) + 'px'; };
    c.onpointerenter = c.onfocus = on; c.onpointerleave = c.onblur = () => tip.hidden = true; return c;
  }));
}
function list() {
  const f = $('recw').value, all = book.moves.filter(m => !f || m.name === f); $('recmore').hidden = all.length <= shown; $('reccsv').disabled = !all.length;
  $('reclist').replaceChildren(...(all.length ? all.slice(0, shown).map(m => {
    const l = N('li'), d = N('div'), r = N('div', 'amt2'), sub = N('small', '', `${new Date(m.at.slice(0, 16)).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })} · ${m.name} on ${m.net}`);
    if (m.see) { const a = N('a', '', 'See it'); a.href = m.see; a.target = '_blank'; a.rel = 'noopener noreferrer'; sub.append(' · ', a); } d.append(N('b', '', `${KIND[m.kind]}: ${coins(m)}`), sub); r.append(N('b', m.kind, (m.kind === 'in' ? '+' : m.kind === 'out' ? '−' : '') + money(m.worth))); l.append(d, r); return l;
  }) : [N('li', 'soft', 'Nothing has come in or gone out yet. It will show up here by itself.')]));
}
function save() {
  const f = $('recw').value, q = v => { v = String(v ?? ''); if (/^[=+\-@\t]/.test(v) && isNaN(v)) v = "'" + v; return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; }; // a wallet name must never run as a formula
  const rows = [['Date', 'Time', 'Wallet', 'Network', 'What', 'Coin', 'Amount', `Value in ${H.code()}`, 'Value in USD', 'Link'], ...book.moves.filter(m => !f || m.name === f).map(m => [m.at.slice(0, 10), m.at.slice(11, 16), m.name, m.net, KIND[m.kind], m.coin, m.amount, m.worth == null ? '' : m.worth / 100, m.usd == null ? '' : m.usd.toFixed(2), m.see])];
  const a = N('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(q).join(',')).join('\r\n')], { type: 'text/csv' })); a.download = `tenpiece-wallet-records-${new Date().toISOString().slice(0, 10)}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4);
}
