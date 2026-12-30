// Talking to Tenpiece. The recording goes to our own server, which passes it to Deepgram and keeps nothing.
const $ = i => document.getElementById(i), MOST = 30000; let rec = null, timer, sound = null, busy = false, spots = [];
const face = (s, on, label) => { $(s.id).classList.toggle('on', on); $(s.id).setAttribute('aria-pressed', on); $(s.id).setAttribute('aria-label', label); $(s.id + 't').textContent = label; };
const note = (s, m) => { $(s.id + 'n').hidden = !m; $(s.id + 'n').textContent = m || ''; };
export const can = () => !!(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
// Each spot is a microphone button: {id, ask(words), aloud: whether the answer is read back}
export function init(...all) { spots = all; for (const s of all) $(s.id).onclick = () => rec ? rec.stop() : start(s); }
export function show(on) { for (const s of spots) $(s.id).hidden = !on || !can(); }
async function start(s) {
  if (busy) return; busy = true; sound?.pause(); note(s, ''); let mic;
  try { mic = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { busy = false; return note(s, "The microphone is blocked for this site. Allow it in your browser's site settings, or type instead."); }
  const kind = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/webm', 'audio/ogg;codecs=opus'].find(k => MediaRecorder.isTypeSupported(k)), bits = []; rec = new MediaRecorder(mic, kind ? { mimeType: kind } : {}); busy = false;
  rec.ondataavailable = e => e.data.size && bits.push(e.data);
  rec.onstop = async () => { clearTimeout(timer); mic.getTracks().forEach(t => t.stop()); const type = rec.mimeType || kind; rec = null; face(s, false, 'Talk'); await send(s, new Blob(bits, { type })); };
  rec.start(); face(s, true, 'Tap when done'); note(s, 'Listening…'); timer = setTimeout(() => rec?.stop(), MOST);
}
async function send(s, blob) {
  busy = true; $(s.id).disabled = true; note(s, 'Working out what you said…');
  try {
    const r = await fetch('/api/voice', { method: 'POST', headers: { 'Content-Type': blob.type }, body: blob }), d = await r.json(); if (!r.ok) return note(s, d.error); note(s, '');
    const said = await s.ask(d.text); if (said && s.aloud) answer(said, s);   // not waited for, so the button is ready again at once
  } catch { note(s, "I can't be reached just now. Check your internet, or type instead."); } finally { busy = false; $(s.id).disabled = false; }
}
// Spoken to, it speaks back, unless the phone is already ringing
async function answer(text, s) { if (s.hushed?.()) return; let v = 'low'; try { v = localStorage.voice || 'low'; } catch { } if (v === 'off') return; try { const r = await fetch('/api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, voice: v }) }); if (!r.ok) return; const u = URL.createObjectURL(await r.blob()); sound = new Audio(u); sound.onended = () => URL.revokeObjectURL(u); await sound.play(); } catch { } }
