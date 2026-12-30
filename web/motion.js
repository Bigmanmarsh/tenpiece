// All the movement on the page. Everything here is decoration: the page says the same with it switched off,
// and it stays still for people who ask their device for less motion.
export const calm = () => matchMedia('(prefers-reduced-motion:reduce)').matches || document.hidden;
const OUT = 'cubic-bezier(.2,.8,.2,1)', INK = ['#ffd21f', '#ffd21f', '#b3202a', '#9fada8'];
const play = (el, frames, o) => el.animate(frames, { easing: OUT, fill: 'backwards', ...o });

// Numbers run up or down to their new value. The key remembers where the last one stopped, even when the element is new.
const runs = new Map();
export function count(el, key, to, say) {
  const old = runs.get(key), from = old ? old.now : 0; cancelAnimationFrame(old?.id); clearTimeout(old?.end); const run = { now: to }; runs.set(key, run); el.textContent = say(to);
  if (calm() || from === to || !isFinite(to)) return; const t0 = performance.now(), len = 520; run.now = from; el.textContent = say(from);
  const step = t => { const k = Math.min(1, Math.max(0, t - t0) / len), e = 1 - (1 - k) ** 3; run.now = k < 1 ? Math.round(from + (to - from) * e) : to; el.textContent = say(run.now); if (k < 1) run.id = requestAnimationFrame(step); };
  run.id = requestAnimationFrame(step); run.end = setTimeout(() => { cancelAnimationFrame(run.id); run.now = to; el.textContent = say(to); }, len + 250); // never left halfway
}

export const stop = key => { const r = runs.get(key); if (r) { cancelAnimationFrame(r.id); clearTimeout(r.end); runs.delete(key); } };

// Coins fall into a spot. They sit on top of the page and remove themselves.
function bit(x, y, size, colour, slice) { const b = document.createElement('i'); b.className = 'bit' + (slice ? ' slice' : ''); b.style.cssText = `left:${x - size / 2}px;top:${y - size / 2}px;width:${size}px;height:${size}px;--c:${colour}`; document.body.append(b); return b; }
export function coins(el, n = 7) {
  if (calm() || !el?.isConnected) return; const r = el.getBoundingClientRect(); if (!r.width || r.bottom < 0 || r.top > innerHeight) return;
  for (let i = 0; i < n; i++) { const x = r.left + r.width * (.2 + .6 * Math.random()), y = r.top + r.height * .6, s = 14 + Math.random() * 10, b = bit(x, y, s, '#ffd21f'), h = Math.min(190, y + 20);
    play(b, [{ transform: `translate(${(Math.random() - .5) * 70}px,${-h}px) rotateY(0)`, opacity: 0 }, { opacity: 1, offset: .2 }, { transform: 'translate(0,0) rotateY(540deg)', opacity: 1, offset: .85 }, { transform: 'translate(0,4px) rotateY(540deg) scale(.3)', opacity: 0 }], { duration: 760, delay: i * 70, easing: 'cubic-bezier(.5,0,.9,.6)' }).finished.finally(() => b.remove()); }
}
export function party(el, n = 44) {
  if (calm() || !el?.isConnected) return; const r = el.getBoundingClientRect(), x = Math.min(innerWidth, r.left + r.width / 2), y = Math.max(90, r.top + r.height * .45);
  for (let i = 0; i < n; i++) { const b = bit(x, y, 10 + Math.random() * 14, INK[i % 4], i % 3), a = Math.random() * Math.PI * 2, d = 120 + Math.random() * Math.min(430, innerWidth * .42), dx = Math.cos(a) * d, dy = Math.sin(a) * d * .6 - 110, w = Math.random() * 720 - 360;
    play(b, [{ transform: 'scale(.2)', opacity: 1 }, { transform: `translate(${dx}px,${dy}px) rotate(${w}deg)`, opacity: 1, offset: .5 }, { transform: `translate(${dx * 1.15}px,${dy + 330}px) rotate(${w * 2}deg)`, opacity: 0 }], { duration: 1500 + Math.random() * 800, easing: 'cubic-bezier(.15,.7,.5,1)' }).finished.finally(() => b.remove()); }
}

// The goal picture. New pieces fly in from both sides; a piece that fills up jumps into place.
export function gather(pieces) { if (calm()) return; pieces.forEach(([g, end], i) => play(g, [{ transform: `translate(${(i - 4.5) * 34}px,${i % 2 ? -90 : 90}px) rotate(${i % 2 ? -5 : 5}deg)`, opacity: 0 }, { transform: end, opacity: 1 }], { duration: 850, delay: 45 * i })); }
// Waits until something is on screen, for a few seconds at most
function seen(el, go) { const io = new IntersectionObserver(l => { if (l.some(e => e.isIntersecting)) { io.disconnect(); go(); } }, { threshold: .6 }); io.observe(el); setTimeout(() => io.disconnect(), 4000); }
export function snap(pieces, before, now) { if (!calm()) seen(pieces[0][0].ownerSVGElement, () => pieces[0][0].isConnected && jump(pieces, before, now)); }
function jump(pieces, before, now) {
  const n = pieces.length, a = Math.floor(before * n + 1e-9), b = Math.max(a, Math.min(n - 1, Math.ceil(now * n - 1e-9) - 1));
  for (let i = a; i <= b; i++) { const [g, end] = pieces[i]; g.animate([{ transform: end }, { transform: `${end} translateY(-16px)`, offset: .4 }, { transform: end }], { duration: 480, delay: 620 + (i - a) * 90, easing: 'cubic-bezier(.3,1.5,.5,1)' }); }
  setTimeout(() => coins(pieces[b][0], 6 + Math.min(8, (b - a) * 3)), 60); if ([.25, .5, .75, 1].some(q => before < q && now >= q)) setTimeout(() => party(pieces[0][0].ownerSVGElement, now >= 1 ? 90 : 40), 900);
}
export const pulse = els => { if (!calm()) els.forEach(e => e.animate([{ opacity: .35 }, { opacity: 1 }], { duration: 420, easing: 'ease-out' })); };

// Things arrive once, the first time they are seen
export const enter = (el, o = {}) => { if (!calm()) play(el, [{ opacity: 0, transform: `translate(${o.x || 0}px,${o.y ?? 16}px) scale(${o.s || 1})` }, { opacity: 1, transform: 'none' }], { duration: o.d || 420, delay: o.wait || 0 }); };
export const flash = el => { if (!calm()) el.animate([{ background: '#ffd21f' }, { background: '#ffd21f00' }], { duration: 1300, easing: 'ease-out' }); };
export function reveal(els) {
  if (calm() || !('IntersectionObserver' in window)) return; const io = new IntersectionObserver(l => { let k = 0; for (const e of l) if (e.isIntersecting) { io.unobserve(e.target); enter(e.target, { y: 26, d: 560, wait: 80 * k++ }); } }, { threshold: .02 }); els.forEach(e => io.observe(e));
}
// The logo's loose slices slide in on arrival, and close up when pointed at
export function logo(a) {
  const parts = [...a.querySelectorAll('g[transform]')].map((g, i) => { const m = g.getAttribute('transform').match(/-?[\d.]+/g).map(Number); return [g, `translate(${m[0]}px,${m[1]}px)`, i]; });
  if (!calm()) parts.forEach(([g, end, i]) => play(g, [{ transform: `translate(${40 + i * 14}px,${i % 2 ? -46 : 40}px)`, opacity: 0 }, { transform: end, opacity: 1 }], { duration: 700, delay: 120 + i * 110 }));
  a.addEventListener('pointerenter', () => calm() || parts.forEach(([g, end]) => g.animate([{ transform: end }, { transform: 'translate(0px,0px)', offset: .35 }, { transform: 'translate(0px,0px)', offset: .7 }, { transform: end }], { duration: 900, easing: OUT })));
}
// Changing from the questions to the plan: the picture travels to its new place
export async function change(go) { if (calm() || !document.startViewTransition) return go(); const v = document.startViewTransition(go); v.ready.catch(() => { }); v.finished.catch(() => { }); await v.updateCallbackDone; }
