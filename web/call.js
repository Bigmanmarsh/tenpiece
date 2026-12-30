// The phone. It rings, you answer, and the you who already has the thing talks. When there is a choice, two of you are on the line.
// Voices come from Deepgram through our server. If that is off, the browser's own voice reads the lines, and the words are always on the screen.
const N = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const long = s => s ? new Date(s + 'T12:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) : 'No date yet';
let H, ctx = null, box = null, turn = 0, tone = null, live = [], voiced = false, onair = false;
const get = (k, d) => { try { return localStorage[k] ?? d; } catch { return d; } }, set = (k, v) => { try { localStorage[k] = v; } catch { } };
export const quiet = () => get('nocalls', '') === '1';
export const busy = () => !!box?.open;
export const show = on => { voiced = !!on; };
const unlock = () => { try { ctx ??= new AudioContext(); if (ctx.state === 'suspended') ctx.resume(); } catch { } };
export function init(hooks) { H = hooks; for (const e of ['pointerdown', 'keydown']) addEventListener(e, unlock, { capture: true, passive: true }); }

// ---- Sound
function ringing(on) {
  clearInterval(tone); tone = null; if (!on || !ctx || ctx.state !== 'running') return;
  const once = () => { if (ctx.state !== 'running') return; const t = ctx.currentTime, g = ctx.createGain(); g.connect(ctx.destination); g.gain.setValueAtTime(0, t); for (const s of [0, .55]) { g.gain.setTargetAtTime(.09, t + s, .02); g.gain.setTargetAtTime(0, t + s + .38, .03); } for (const f of [440, 554]) { const o = ctx.createOscillator(); o.frequency.value = f; o.connect(g); o.start(t); o.stop(t + 1.1); } live.push(g); };
  once(); tone = setInterval(once, 2200); navigator.vibrate?.([300, 150, 300]);
}
function hush() { ringing(false); for (const x of live) try { x.stop?.(); x.disconnect?.(); } catch { } live = []; try { speechSynthesis.cancel(); } catch { } }
async function fetched(l) {
  try { const r = await fetch('/api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: l.t, voice: get('voice', 'low') }) }); return r.ok && ctx ? await ctx.decodeAudioData(await r.arrayBuffer()) : null; } catch { return null; }
}
const wait = ms => new Promise(r => setTimeout(r, ms));
const reading = t => 900 + t.length * 52;   // long enough to read it when there is no voice
// Both of you have the same voice. The other one is a touch lower and slower, and sits on the other side.
async function say(l, sound, me) {
  if (sound && ctx?.state === 'running') return new Promise(done => { const s = ctx.createBufferSource(), p = ctx.createStereoPanner(), hi = ctx.createBiquadFilter(); hi.type = 'highpass'; hi.frequency.value = 180; s.buffer = sound; s.playbackRate.value = l.w === 'b' ? .92 : 1; p.pan.value = l.w === 'b' ? .35 : -.2; s.connect(hi).connect(p).connect(ctx.destination); s.onended = done; live.push(s); s.start(); setTimeout(done, sound.duration * 1150 + 1500); });
  const sp = window.speechSynthesis, all = sp?.getVoices().filter(v => /^en/i.test(v.lang) && v.localService) || [];   // only voices that live on this device, so the words stay here
  if (!all.length || get('voice', 'low') === 'off') return wait(reading(l.t));
  return new Promise(done => { const high = get('voice', 'low') === 'high', u = new SpeechSynthesisUtterance(l.t.replace(/₦\s?([\d,.]+)/g, '$1 naira')), like = high ? /female|zira|ava|aria|jenny|samantha|susan|libby|sonia|ezinne/i : /\bmale|david|mark|guy|andrew|ryan|daniel|george|abeo/i; u.voice = all.find(v => like.test(v.name)) || all.find(v => v.default) || all[0]; u.lang = u.voice.lang; u.pitch = l.w === 'b' ? .75 : 1.05; u.rate = l.w === 'b' ? .95 : 1.05; const end = setTimeout(done, l.t.length * 105 + 3500); u.onend = () => { clearTimeout(end); done(); }; u.onerror = async e => { clearTimeout(end); if (!/cancel|interrupt/.test(e.error)) await wait(reading(l.t)); done(); }; if (me !== turn) return done(); sp.speak(u); });
}

// ---- The phone on the screen
function button(cls, text, go) { const b = N('button', 'b ' + cls, text); b.type = 'button'; b.onclick = go; return b; }
function person(w, call, hidden) {
  const d = N('div', 'pers'); d.dataset.k = w.k; const pic = N('div', 'ppic'); pic.setAttribute('aria-hidden', 'true'); pic.append(H.picture(w.what)); const day = N('p', 'pday n', hidden ? 'When?' : long(w.day)); d.append(pic, day, N('p', 'ptag', w.tag ? 'You, who ' + w.tag : `You, the day you get the ${call.goal}`)); if (w.home) d.append(N('p', 'phome', 'Living on ' + w.home)); return d;
}
export function close() { turn++; onair = false; hush(); if (box?.open) box.close(); }
// asked: they tapped to hear it. Otherwise it only rings when they have not switched calls off.
export function ring(call, asked) {
  if (!call?.lines?.length || (quiet() && !asked) || busy()) return false; const me = ++turn; hush(); unlock();
  if (!box) { box = N('dialog'); box.id = 'phone'; box.addEventListener('close', () => { turn++; onair = false; hush(); }); document.body.append(box); }
  const two = call.who.length > 1, head = N('p', 'pwhat', call.kind === 'other' ? 'Calling the other you' : two ? 'Both of you are calling' : 'You are calling'); head.id = 'phoneh'; const ppl = N('div', 'ppl' + (two ? ' duo' : '')); ppl.append(...call.who.map((w, i) => person(w, call, ['choice', 'order'].includes(call.kind) && i === 1)));
  const cap = N('p', 'pcap'); cap.setAttribute('aria-live', 'polite'); const row = N('div', 'prow'), sounds = voiced && ctx && get('voice', 'low') !== 'off' ? call.lines.map(fetched) : [];
  const answer = button('yes', 'Answer', () => { unlock(); talk(call, me, { head, ppl, cap, row, sounds }); });
  row.append(button('no', 'Not now', close), answer); box.className = 'ring'; box.setAttribute('aria-labelledby', 'phoneh'); box.replaceChildren(head, ppl, cap, row); box.showModal(); answer.focus();
  if (call.kind === 'other') { ringing(true); Promise.all([wait(1500), Promise.race([sounds[0], wait(5000)])]).then(() => me === turn && !onair && answer.click()); }   // it keeps ringing until the voice is ready
  else ringing(true); return true;
}
async function talk(call, me, { head, ppl, cap, row, sounds }) {
  if (onair && me === turn) return; onair = true; hush(); box.className = 'talk'; head.textContent = call.who.length > 1 ? 'You, you and you' : 'On the phone with yourself';
  const v = N('select', 'pvoice'); v.setAttribute('aria-label', 'Voice'); for (const [k, t] of [['low', 'Lower voice'], ['high', 'Higher voice'], ['off', 'No voice, just words']]) { const o = N('option', '', t); o.value = k; v.append(o); } v.value = get('voice', 'low'); v.onchange = () => { set('voice', v.value); hush(); };
  row.replaceChildren(v, button('no', 'Hang up', () => done(call, { head, ppl, cap, row }))); 
  for (let i = 0; i < call.lines.length; i++) {
    const l = call.lines[i]; if (me !== turn || !onair) return; let s = null; if (sounds[i]) s = await Promise.race([sounds[i], wait(6000).then(() => null)]); if (me !== turn || !onair) return;
    for (const p of ppl.children) { p.classList.toggle('on', p.dataset.k === l.w); const w = call.who.find(w => w.k === p.dataset.k), d = p.querySelector('.pday'); if (l.w === w.k && d.textContent === 'When?' && (l.t.includes(long(w.day)) || !w.day && /four years/.test(l.t))) { d.textContent = long(w.day); d.classList.add('told'); } }
    cap.textContent = l.t; await say(l, get('voice', 'low') === 'off' ? null : s, me); if (me !== turn || !onair) return; await wait(260);
  }
  done(call, { head, ppl, cap, row });
}
function done(call, { head, ppl, cap, row }) {
  turn++; onair = false; hush(); const again = () => { const me = ++turn; talk(call, me, { head, ppl, cap, row, sounds: voiced ? call.lines.map(fetched) : [] }); };
  if (!call.ask) return box.close();
  box.className = 'after'; for (const p of ppl.children) { p.classList.remove('on'); p.querySelector('.pday').textContent = long(call.who.find(w => w.k === p.dataset.k).day); }
  head.textContent = call.title ? call.title : call.wait ? `${call.wait.toLocaleString()} day${call.wait === 1 ? '' : 's'} between the two of you` : 'What will you do?'; const both = call.ask.flat().length > 1; cap.textContent = call.asks ? call.asks : both ? 'Which one do you want to be? The other one carries on without you, and you can ring them.' : `There isn't enough put aside for it yet. The you who bought it carries on without you, and you can ring them.`;
  row.replaceChildren(...call.ask.flat().map((b, i) => button(i ? '' : 'yes', b.t, () => { box.close(); H.act(b.d, b.t); })), button('link', 'Hear it again', again), button('link', 'Decide later', close)); row.firstElementChild.focus();
}
