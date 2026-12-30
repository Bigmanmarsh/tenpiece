// Public wallet addresses to watch, and nothing else.
const $ = i => document.getElementById(i), N = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
let H, list = [], timer;
// Caught here, before anything leaves this browser
const secret = t => (t.toLowerCase().match(/[a-z]{3,}/g) || []).length >= 10 || /^((0x)?[0-9a-fA-F]{64}|[1-9A-HJ-NP-Za-km-z]{80,90}|[5KL][1-9A-HJ-NP-Za-km-z]{50,51})$/.test(t);
const small = a => a.slice(0, 6) + '…' + a.slice(-4), tell = (m, bad) => { $('waln').textContent = m; $('waln').classList.toggle('bad', !!bad); };
export function init(hooks) {
  H = hooks;
  $('walf').onsubmit = async e => {
    e.preventDefault(); const a = $('wala').value.trim(); if (!a) return $('wala').focus();
    if (secret(a)) { $('wala').value = ''; return tell('That looks like a secret phrase or private key. It was not sent or saved. Never paste it anywhere: anyone who sees it can take your money.', true); }
    $('walb').disabled = true; tell('Adding it…'); const err = await H.add({ add: a, name: $('waln2').value, zone: Intl.DateTimeFormat().resolvedOptions().timeZone }); $('walb').disabled = false;
    if (err) return tell(err, true); $('wala').value = $('waln2').value = ''; tell('Added. New money will show up in the chat, usually within a few minutes.'); setTimeout(H.check, 7000);
  };
}
export function show(r) { // after every visit to the account
  list = r?.wallets || []; $('wallets').hidden = H.example() || !r?.push; clearInterval(timer);
  $('wall').replaceChildren(...list.map(w => { const l = N('li'), d = N('div'), b = N('button', 'b link', 'Remove'); d.append(N('b', '', w.name), N('small', '', `${small(w.address)} · ${w.on}`)); b.setAttribute('aria-label', `Remove ${w.name}`); b.onclick = () => confirm(`Stop watching ${w.name}? Its records are deleted too, so download them first if you want them.`) && H.remove(w.address); l.append(d, b); return l; }));
  H.records(list.length); if (list.length) timer = setInterval(() => document.hidden || H.check(), 30000);
}
