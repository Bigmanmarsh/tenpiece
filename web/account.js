// Keeps a signed-in person's plan the same on every device. Signed out, it does nothing.
const read = k => { try { return JSON.parse(localStorage[k] || 'null'); } catch { return null; } };
let me = null, erases = false, version = 0, last = 'null', busy = false, holding = false, timer, H;
const now = () => JSON.stringify(H.get()), link = dirty => { try { localStorage.sync = JSON.stringify({ id: me.id, version, dirty }); } catch { } };
const send = (path, body = {}) => fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
const take = plan => { last = JSON.stringify(plan); link(false); H.use(plan); };
export const signedIn = () => !!me;

export async function start(hooks) {
  H = hooks; let r; try { r = await (await fetch('/api/me')).json(); } catch { return; }
  if (!r.user) return H.state(null, r);
  me = r.user; erases = r.erases; version = r.version; H.state(me, r); if (H.only) { holding = true; return; }  // looking at the example: leave real plans alone
  const mine = H.get(), theirs = r.plan, s = read('sync'), a = JSON.stringify(mine), b = JSON.stringify(theirs); last = b;
  if (a === b) return link(false);
  if (s && s.id !== me.id) { H.other(); return take(theirs); }            // someone else's plan was left in this browser: never mix the two
  if (s && s.dirty && s.version === version) return changed();  // a change that had not reached the account yet
  if (s) { if (s.dirty) H.say('Your book was changed on another device, so this shows the newest one. Check that your last change is there.'); return take(theirs); }
  if (!theirs) return changed();
  if (!mine) return take(theirs);
  holding = true; const keepMine = await H.choose(theirs, mine); holding = false;
  keepMine ? changed() : take(theirs);
}
export function changed() { // call after any change; it saves only when something really differs
  if (!me || holding || now() === last) return;
  link(true); clearTimeout(timer); timer = setTimeout(push, 500);
}
async function push() {
  clearTimeout(timer); timer = null; if (!me || busy) return; const j = now(); if (j === last) return link(false); busy = true;
  try {
    const r = await send('/api/save', { plan: JSON.parse(j), seen: version }), d = await r.json();
    if (r.ok) { version = d.version; last = j; link(now() !== last); H.saved(true); }
    else if (r.status === 409) { version = d.version; H.say('Your book was changed on another device, so this shows the newest one. Check that your last change is there.'); take(d.plan); }
    else if (r.status === 401) { me = null; H.state(null, { ready: true }); H.say('You have been signed out. Your book is still in this browser. Sign in again to save it.'); }
    else { H.saved(false, d.error); }
  } catch { H.saved(false); timer = setTimeout(push, 15000); } finally { busy = false; }
  if (me && now() !== last && !timer) timer = setTimeout(push, 500);
}
// Telegram may have changed the plan while this page was in the background
export async function refresh() {
  if (!me || holding || busy || now() !== last) return; let r; try { r = await (await fetch('/api/me')).json(); } catch { return; }
  if (r.user?.id !== me.id || busy || now() !== last) return; me = r.user; H.state(me, r); if (r.version !== version) { version = r.version; take(r.plan); }
}
// Gives a one-time Telegram link that carries this plan. Without an account yet, this makes one.
export async function connect() {
  return (await attach('/api/telegram', { zone: Intl.DateTimeFormat().resolvedOptions().timeZone }, 'Telegram could not be reached just now. Try again.'))?.url;
}
async function attach(path, body, sorry, quietly) {
  if (me) await push();
  const r = await send(path, { plan: H.get(), ...body }).catch(() => null), d = await r?.json().catch(() => null);
  if (!r?.ok) { if (quietly) return { error: d?.error || sorry }; H.say(d?.error || sorry); return null; }
  const m = await (await fetch('/api/me')).json(); if (!me) { version = m.version; last = JSON.stringify(m.plan); } me = m.user; link(now() !== last); H.state(me, m); changed();
  return d;
}
// Reminders need somewhere to keep the plan, so turning them on makes a nameless account when there is none.
export const remind = body => attach('/api/remind', body, 'Reminders could not be switched on just now. Try again.');
// The same goes for watching wallets. Gives back what went wrong, if anything.
export const watch = async body => (await attach('/api/wallet', body, 'That wallet could not be added just now. Try again.', true)).error;
export async function unwatch(address) { const r = await send('/api/wallet', { remove: address }).catch(() => null); if (!r?.ok) H.say('That wallet could not be removed just now. Try again.'); await refresh(); }
export async function unremind(endpoint) { if (endpoint) await send('/api/remind', { off: endpoint }).catch(() => null); await refresh(); }
const wipe = async () => { try { for (const k of ['plan', 'sync', 'chat']) localStorage.removeItem(k); } catch { } await H.quiet(); location.href = '/'; };
export async function leave() {
  if (!me.google && !confirm(me.chat ? 'This takes your book off this browser. It stays in Telegram.' : 'You have not finished connecting Telegram, so this deletes your book. Continue?')) return;
  if (!holding) await push(); if (!holding && now() !== last && !confirm('Your last change has not reached your account yet. Sign out anyway and lose it?')) return;
  const r = await send('/auth/signout').catch(() => null); if (!r?.ok) return H.say('You could not be signed out just now. Try again.'); wipe();
}
export async function forget() {
  if (!confirm('Delete your account and everything in it for good? Reminders stop too. This cannot be undone.' + (me.google && !erases ? ' WorkOS, which runs our Google sign-in, keeps your name and email.' : ''))) return;
  const r = await send('/api/forget').catch(() => null); if (!r?.ok) return H.say((await r?.json().catch(() => null))?.error || 'Your account could not be deleted just now. Try again.'); wipe();
}
