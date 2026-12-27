'use strict';
/* Shadowing: hear a sentence, say it yourself, then compare the two recordings.
   A recording stays in the memory of this page and is gone when the card changes. Only "Check my words" passes it on, to the
   local server, which hands it to Whisper on this computer and keeps nothing.
   Needs: practice_session.js, audio.js, shadow_mic.js (recording), shadow_words.js (Check my words) */
const SH = {gen: 0, s: null, state: 'idle', spk: null, me: null, part: null, round: 0, run: false, live: null, words: null, src: null, ctx: null, off: null};
const shHere = g => g === SH.gen && !!$('#shadow');
const shCtx = () => { SH.ctx = SH.ctx || new (window.AudioContext || window.webkitAudioContext)(); SH.ctx.resume?.(); return SH.ctx; };

/* ---------- the card ---------- */
function drawShadow(s) {
  shStop(); if (SH.url) URL.revokeObjectURL(SH.url); Object.assign(SH, {s, spk: null, me: null, words: null, part: null, url: null}); const g = SH.gen, tog = P.shTogether;
  $('#shadow').innerHTML = `<span class="q-label">Listen, then say it the same way</span>
    <div class="shtext ${P.shHide ? 'veil' : ''}" id="shtext"><div class="q-text no" ${tAttr()}>${nwords(s.norwegian)}</div>${trOf(s) ? `<div class="q-en" ${sAttr()}>${esc(trOf(s))}</div>` : ''}</div>
    <div class="shset"><div class="seg" role="group" aria-label="When to speak"><button class="${tog ? '' : 'on'}" data-act="sh-how" data-v="" aria-pressed="${!tog}">After the speaker</button><button class="${tog ? 'on' : ''}" data-act="sh-how" data-v="1" aria-pressed="${!!tog}">Together</button></div>
      <button class="btn sm ghost" data-act="sh-hide">${ic('eye', 16)} <span>${P.shHide ? 'Show text' : 'Hide text'}</span></button>
      <label class="shrate">Speed <select data-chg="sh-rate">${[...new Set([.6, .75, .9, 1, 1.15, +P.rate || 1])].sort().map(r => `<option value="${r}" ${r === (+P.rate || 1) ? 'selected' : ''}>${r}×</option>`).join('')}</select></label>
      <label class="shrate" title="Record several times in a row without touching anything">Rounds <select data-chg="pref" data-k="shRounds" data-num="1">${[1, 3, 5, 10].map(r => `<option value="${r}" ${r === (+P.shRounds || 1) ? 'selected' : ''}>${r}</option>`).join('')}</select></label></div>
    <div class="shset">${[...(shInline() ? [] : [['shNext', 'Hands-free', 'After the rounds it goes on to the next sentence by itself']]), ['shEnds', 'Auto-stop', 'The recording ends by itself about a second after you stop speaking']].map(([k, n, t]) => `<label class="switch shrate" title="${t}"><input type="checkbox" data-chg="pref" data-k="${k}" ${P[k] ? 'checked' : ''}> ${n}</label>`).join('')}
      <label class="switch shrate" title="Whisper writes down what it heard: right words green, nearly right ones amber, wrong ones red (K)"><input type="checkbox" id="shcheck" data-chg="sh-check" ${P.shCheck ? 'checked' : ''}> Check my words</label><select id="shmodel" class="shmodel" data-chg="sh-model" aria-label="Whisper model" title="Until you close this page. The default for each language is in Settings." hidden></select></div>
    <div class="shrows">
      ${[['spk', 'Speaker', 'R'], ['me', 'You', 'M']].map(([k, n, key]) => `<div class="shrow ${k}"><button class="icon-btn" id="sh-${k}" data-act="sh-play" data-v="${k}" title="Play ${n === 'You' ? 'your voice' : 'the speaker'} (${key})" aria-label="Play ${n === 'You' ? 'your voice' : 'the speaker'}" ${k === 'me' ? 'disabled' : ''}>${ic('play', 18)}</button><b>${n}</b><span class="shwave"><canvas id="shw-${k}" role="img" aria-label="Sound wave" title="Click to play from here${k === 'spk' ? '; drag to practise only a part' : ''}"></canvas><i id="shh-${k}" hidden></i></span><span class="shdur" id="shd-${k}"></span></div>`).join('')}
      <div class="shtools"><div class="seg" id="shparts" role="group" aria-label="Which part" hidden>${[['', 'Whole'], ['a', 'First half'], ['b', 'Second half']].map(p => `<button data-act="sh-part" data-v="${p[0]}">${p[1]}</button>`).join('')}</div>
        <button class="btn sm ghost" id="shloop" data-act="sh-loop" title="Play the speaker again and again (L)" aria-pressed="false">${ic('rotate', 15)} Loop</button>
        <button class="btn sm ghost ${P.shMelody === false ? '' : 'on'}" data-act="sh-melody" aria-pressed="${P.shMelody !== false}" title="The line shows how high the voice is. In your row the dotted line is the speaker, stretched to your length.">${ic('wave', 15)} Melody</button></div></div>
    <div class="shwords" id="shwords" role="status" hidden></div>
    <div class="shctl"><button class="shrec" id="shrec" data-act="sh-rec">${ic('mic', 30)}</button><button class="btn" id="shboth" data-act="sh-both" disabled>${ic('headphones', 16)} Hear both <kbd>B</kbd></button></div>
    <p class="muted shmsg" id="shmsg" role="status"></p>
    <div class="grade"><button class="btn bad lg" data-act="grade" data-v="0">${ic('x', 18)} Not yet <kbd>2</kbd></button><button class="btn ok lg" data-act="grade" data-v="1">${ic('check', 18)} Got it <kbd>1</kbd></button></div>
    ${shInline() ? '<button class="btn ghost" data-act="sh-close">Back to the answer</button>' : `<button class="btn ghost" data-act="skip">${ic('skip', 16)} Skip</button>`}`;
  markWords($('#shadow')); shState('idle'); shDraw(); shDrag($('#shw-spk'));
  /* after a click on a switch or list the keys work again (Space = record), not the switch */
  const box = $('#shadow'); let mouse = false; box.onpointerdown = () => { mouse = true; }; box.onkeydown = () => { mouse = false; }; box.onchange = e => { if (mouse) e.target.blur(); };
  $('#shw-me').onclick = e => { if (SH.state === 'idle' && SH.me) shPlay('me', shAt(e, SH.me)); };
  shLoad(s, g).then(() => { if (shHere(g)) shAhead(); });
  if (SH.run) shRecord(); else if (P.autoplay) shPlay('spk');
}
const shSay = (t, bad) => { const m = $('#shmsg'); if (m) { m.textContent = t; m.classList.toggle('w-extra', !!bad); } };
function shState(st, msg) {
  SH.state = st; const b = $('#shrec'); if (!b) return;
  const on = st !== 'idle' && st !== 'ask';
  b.classList.toggle('on', st === 'rec'); b.classList.toggle('wait', st === 'listen' || st === 'mine' || st === 'loop'); b.style.setProperty('--lv', 0);
  b.innerHTML = ic(on ? 'stop' : 'mic', 30); b.title = on ? 'Stop (Space)' : 'Record (Space)'; b.setAttribute('aria-label', on ? 'Stop' : 'Record your voice');
  $('#shboth').disabled = !SH.me || on; $('#sh-me').disabled = !SH.me || on; $('#sh-spk').disabled = on; $$('#shparts button').forEach(x => { x.disabled = on; }); const lp = $('#shloop'); lp.classList.toggle('on', st === 'loop'); lp.setAttribute('aria-pressed', st === 'loop'); lp.disabled = on && st !== 'loop';
  shSay(msg || (SH.me ? shCompare() : P.shTogether ? 'Press record and speak with the speaker. Use headphones, so only your voice is recorded.' : 'Press record: the speaker goes first, then it is your turn. Drag over the speaker’s wave to practise only a part.'));
}

/* ---------- sound ---------- */
/* {buf, a, b, from, to}: a decoded sound; the voice in it goes from a to b (seconds), and it is played from `from` to `to`.
   Louder than the noise of the room; a single click is not a voice. */
function shTrim(buf, before = .08, after = .15) {
  const d = buf.getChannelData(0), n = Math.floor(buf.sampleRate / 100), lv = [];
  for (let i = 0; i + n <= d.length; i += n) { let e = 0; for (let j = i; j < i + n; j++) e += d[j] * d[j]; lv.push(Math.sqrt(e / n)); }
  const top = lv.reduce((a, b) => Math.max(a, b), 0), noise = [...lv].sort((x, y) => x - y)[Math.floor(lv.length / 10)] || 0, min = Math.max(Math.min(top * .2, Math.max(top * .06, noise * 3)), .003);
  const run = (i, k) => lv[i] > min && [1, 2, 3, 4].filter(m => lv[i + k * m] > min).length >= 2;
  let a = 0, b = lv.length - 1; while (a <= b && !run(a, 1)) a++; while (b > a && !run(b, -1)) b--;
  if (a >= b) return {buf, a: 0, b: buf.duration, from: 0, to: buf.duration, silent: true};
  let still = 0, pause = 0; for (let i = a; i <= b; i++) { still = lv[i] > min ? 0 : still + 1; pause = Math.max(pause, still); }
  a /= 100; b = Math.min(buf.duration, (b + 1) / 100);
  return {buf, a, b, from: Math.max(0, a - before), to: Math.min(buf.duration, b + after), pause: pause / 100, silent: top < .006};
}
async function shLoad(s, g) {
  try {
    const r = await fetch(AU.src(s.norwegian, LX.t, P.engine === 'browser')); if (!r.ok) return;     /* a browser voice cannot be drawn */
    const blob = await r.blob(), buf = await shCtx().decodeAudioData(await blob.arrayBuffer()); if (!shHere(g)) return;
    SH.spk = shTrim(buf); SH.spk.f0 = shPitch(SH.spk); SH.url = URL.createObjectURL(blob); $('#shparts').hidden = SH.spk.silent || SH.spk.to - SH.spk.from < 1; shPart(null);
  } catch { }
}
/* how long a voice lasts as it is heard: the speaker can be slowed down */
const shRate = k => k === 'spk' ? +P.rate || 1 : 1, shLen = k => { const x = SH[k]; return x ? (x.b - x.a) / shRate(k) : 0; };
/* Both waves on one time scale, and both voices begin at the same place (yours at the start of the chosen part).
   Gives the whole width in seconds; x.x0 and x.w0 = where the wave of x starts and how wide it is, 0 to 1. */
function shPlace() {
  const {spk, me, part} = SH, at = {}, ks = ['spk', 'me'].filter(k => SH[k] && !(k === 'me' && SH.live)), long = k => (SH[k].to - SH[k].from) / shRate(k);
  if (spk) at.spk = 0;
  if (me) at.me = spk ? (Math.max(spk.a, part ? part.from : 0) - spk.from) / shRate('spk') - (me.a - me.from) : 0;
  const low = Math.min(0, ...ks.map(k => at[k])), all = Math.max(.5, SH.live ? SH.live.length / 100 : 0, ...ks.map(k => at[k] - low + long(k)));
  for (const k of ks) { SH[k].x0 = (at[k] - low) / all; SH[k].w0 = long(k) / all; }
  return all;
}
let shRaf = 0;
const shDrawSoon = () => { shRaf = shRaf || requestAnimationFrame(() => { shRaf = 0; if ($('#shadow')) shDraw(); else if ($('#saywave')) sayDraw(); }); };
function shDraw() {
  const all = shPlace(), line = P.shMelody !== false;
  for (const k of ['spk', 'me']) {
    const c = $('#shw-' + k), x = SH[k]; if (!c) continue;
    const dpr = window.devicePixelRatio || 1, w = c.width = Math.max(40, c.clientWidth * dpr), h = c.height = Math.max(20, c.clientHeight * dpr), g = c.getContext('2d');
    g.fillStyle = getComputedStyle(c).color; $('#shd-' + k).textContent = x ? shLen(k).toFixed(1) + ' s' : '';
    const bar = 3 * dpr, gap = 2 * dpr;
    if (k === 'me' && SH.live) {                                                                 /* recording now */
      const lv = SH.live, top = Math.max(.05, lv.reduce((a, b) => Math.max(a, b), 0)); g.fillStyle = getComputedStyle($('#shrec')).backgroundColor; $('#shd-me').textContent = (lv.length / 100).toFixed(1) + ' s';
      for (let i = 0; i < w; i += bar + gap) { const p = lv.slice(Math.floor(i / w * all * 100), Math.ceil((i + bar + gap) / w * all * 100)); if (!p.length) break; const y = Math.max(2 * dpr, Math.max(...p) / top * h * .94); g.fillRect(i, (h - y) / 2, bar, y); }
      continue;
    }
    if (!x) { g.globalAlpha = .25; for (let i = 0; i < w; i += bar + gap) g.fillRect(i, h / 2 - dpr, bar, 2 * dpr); continue; }
    const x0 = x.x0 * w, wide = x.w0 * w, d = x.buf.getChannelData(0), n = Math.max(1, Math.floor(wide / (bar + gap))), a = Math.floor(x.from * x.buf.sampleRate), step = (x.to - x.from) * x.buf.sampleRate / n, pk = [];
    for (let i = 0; i < n; i++) { let m = 0; for (let j = Math.floor(a + i * step), e = Math.min(d.length, Math.floor(a + (i + 1) * step)); j < e; j += 4) m = Math.max(m, Math.abs(d[j])); pk.push(m); }
    const top = Math.max(...pk) || 1, p = k === 'spk' && SH.part, at = i => x.from + (i + .5) / n * (x.to - x.from);
    pk.forEach((v, i) => { const y = Math.max(2 * dpr, v / top * h * .94); g.globalAlpha = (line ? .38 : 1) * (p && (at(i) < p.from || at(i) > p.to) ? .35 : 1); g.fillRect(x0 + i * (bar + gap), (h - y) / 2, bar, y); });
    g.globalAlpha = 1;
    if (!line) continue;
    const ink = getComputedStyle($('#shadow')).color;
    if (k === 'me' && SH.spk?.f0) { const s = shPiece(), px = wide / (x.to - x.from); shLine(g, SH.spk, s.from, s.to, x0 + (x.a - x.from) * px, (x.b - x.a) * px, h, dpr, ink, true); }
    shLine(g, x, x.from, x.to, x0, wide, h, dpr, ink, false);
  }
}
/* the voice of the speaker, or of the chosen part */
const shPiece = () => { const x = SH.spk, p = SH.part; return !p ? {from: x.a, to: x.b} : Math.min(p.to, x.b) - Math.max(p.from, x.a) > .1 ? {from: Math.max(p.from, x.a), to: Math.min(p.to, x.b)} : {from: p.from, to: p.to}; };
/* the place in a sound (seconds) under the mouse */
const shAt = (e, x) => { const r = $(x === SH.spk ? '#shw-spk' : '#shw-me').getBoundingClientRect(); return x.from + Math.max(0, Math.min(1, ((e.clientX - r.left) / r.width - x.x0) / x.w0)) * (x.to - x.from); };
/* a line that moves over the wave while it is heard */
function shHeads() {
  let on = false;
  for (const k of ['spk', 'me']) {
    const i = $('#shh-' + k), x = SH[k]; if (!i) return;
    const t = !x || !$('#sh-' + k).classList.contains('playing') ? null : k === 'spk' ? AU.el?.currentTime : SH.from + shCtx().currentTime - SH.at;
    i.hidden = t == null; if (t == null) continue; on = true;
    i.style.left = Math.max(0, Math.min(1, x.x0 + (t - x.from) / (x.to - x.from) * x.w0)) * 100 + '%';
  }
  SH.head = on ? requestAnimationFrame(shHeads) : 0;
}
const shHeadsOn = () => { if (!SH.head) SH.head = requestAnimationFrame(shHeads); };
/* the melody from `from` to `to`, drawn over `wide` pixels: 0 is the usual height of that voice, so a low and a high voice can be compared */
function shLine(g, x, from, to, x0, wide, h, dpr, color, dots) {
  if (!x.f0) return; g.save(); g.strokeStyle = color; g.lineWidth = (dots ? 1.5 : 2.2) * dpr; g.globalAlpha = dots ? .6 : 1; g.lineJoin = g.lineCap = 'round'; if (dots) g.setLineDash([dpr, 4 * dpr]);
  let up = false; g.beginPath();
  for (const [t, v] of x.f0) { if (t < from || t > to || v === null) { up = false; continue; }
    const px = x0 + (t - from) / (to - from) * wide, y = h / 2 - Math.max(-9, Math.min(9, v)) / 9 * h * .44; up ? g.lineTo(px, y) : g.moveTo(px, y); up = true; }
  g.stroke(); g.restore();
}
/* The melody of a voice: [time, semitones above its middle, or null where there is no tone], every 12 ms.
   Autocorrelation of the sound at about 8 kHz, between 70 and 420 Hz. Everything is calculated in this page. */
function shPitch(x) {
  if (x.silent) return null;
  const k = Math.max(1, Math.round(x.buf.sampleRate / 8000)), sr = x.buf.sampleRate / k, src = x.buf.getChannelData(0), a = Math.floor(x.from * x.buf.sampleRate), len = Math.floor((x.to - x.from) * sr), d = new Float32Array(len);
  for (let i = 0; i < len; i++) { let m = 0; for (let j = 0; j < k; j++) m += src[a + i * k + j] || 0; d[i] = m / k; }
  const lo = Math.floor(sr / 420), hi = Math.ceil(sr / 70), win = Math.round(sr * .032), hop = Math.round(sr * .012), out = []; let loud = 0;
  for (let i = 0; i + win < len; i += hop) { let e = 0; for (let j = 0; j < win; j++) e += d[i + j] ** 2; loud = Math.max(loud, e); }
  for (let i = 0; i + win + hi < len; i += hop) {
    let e0 = 0; for (let j = 0; j < win; j++) e0 += d[i + j] ** 2;
    const c = []; let best = 0;
    if (e0 > loud * .01) for (let l = lo; l <= hi; l++) { let s = 0, e = 0; for (let j = 0; j < win; j++) { const y = d[i + j + l]; s += d[i + j] * y; e += y * y; } c.push(s / (Math.sqrt(e0 * e) || 1)); best = Math.max(best, c[c.length - 1]); }
    /* the first peak that is nearly the best one: a later one is an octave too low */
    let l = -1; if (best > .6) l = c.findIndex((v, n) => v > best * .9 && v >= (c[n - 1] ?? -1) && v >= (c[n + 1] ?? -1));
    let f = null; if (l >= 0) { const p = c[l - 1] ?? c[l], q = c[l + 1] ?? c[l], z = p - 2 * c[l] + q; f = sr / (l + lo + (z ? (p - q) / 2 / z : 0)); }
    out.push([x.from + (i + win / 2) / sr, f]);
  }
  const all = out.map(o => o[1]).filter(Boolean).sort((p, q) => p - q); if (all.length < 5) return null; const mid = all[all.length >> 1];
  let semi = out.map(o => o[1] ? 12 * Math.log2(o[1] / mid) : null);
  semi = semi.map((v, i) => { if (v === null) return null; const near = semi.slice(Math.max(0, i - 2), i + 3).filter(y => y !== null).sort((p, q) => p - q); return near.length < 3 ? null : near[near.length >> 1]; });   /* drops single wrong points */
  return out.map((o, i) => [o[0], semi[i]]);
}
/* silences inside the voice */
function shPauses(x, from = x.a, to = x.b) {
  const d = x.buf.getChannelData(0), sr = x.buf.sampleRate, n = Math.floor(sr / 50), lv = [];
  for (let i = Math.floor(from * sr); i + n <= Math.min(d.length, to * sr); i += n) { let e = 0; for (let j = i; j < i + n; j++) e += d[j] * d[j]; lv.push(Math.sqrt(e / n)); }
  const min = lv.reduce((p, q) => Math.max(p, q), 0) * .06; let run = 0, count = 0, begun = false;
  for (const v of lv) { if (v > min) { if (begun && run >= 14) count++; run = 0; begun = true; } else run++; }                /* 14 x 20 ms */
  return count;
}
/* what can be measured without judging the pronunciation: speed and pauses */
function shCompare() {
  const me = SH.me, sp = SH.spk; if (!me || !sp || sp.silent) return 'Record again as often as you like. Nothing is saved.';
  const s = shPiece(), rate = +P.rate || 1, a = me.b - me.a, b = (s.to - s.from) / rate, r = a / b, pm = shPauses(me), ps = shPauses(sp, s.from, s.to), t = n => n === 1 ? 'once' : n === 2 ? 'twice' : n + ' times';
  if (r < .5) return `Your recording is much shorter than the speaker (${a.toFixed(1)} s, speaker ${b.toFixed(1)} s). Was all of it recorded?`;
  const speed = r > 1.2 ? `You were ${Math.round((r - 1) * 100)}% slower than the speaker (${a.toFixed(1)} s, speaker ${b.toFixed(1)} s).` : r < .83 ? `You were ${Math.round((1 - r) * 100)}% faster than the speaker (${a.toFixed(1)} s, speaker ${b.toFixed(1)} s).` : 'You spoke at the same speed as the speaker.';
  return speed + (pm > ps ? ` You paused ${t(pm)}, the speaker ${ps ? t(ps) : 'did not'}.` : '');
}

/* ---------- one part of the sentence ---------- */
function shPart(p) {
  SH.part = p; const v = p ? p.half || 'x' : ''; $$('#shparts button').forEach(b => { b.classList.toggle('on', b.dataset.v === v); b.setAttribute('aria-pressed', b.dataset.v === v); }); shDraw();
}
/* cut at the quietest place near the middle, so no word is cut in two */
function shHalf(half) {
  const x = SH.spk; if (!x) return; const d = x.buf.getChannelData(0), sr = x.buf.sampleRate, L = x.to - x.from, n = Math.floor(sr * .04); let at = x.from + L / 2, low = Infinity;
  for (let i = Math.floor((x.from + L * .33) * sr), e = Math.floor((x.from + L * .67) * sr); i + n < e; i += n >> 1) { let s = 0; for (let j = i; j < i + n; j++) s += d[j] * d[j]; if (s < low) { low = s; at = (i + n / 2) / sr; } }
  shPart(half === 'a' ? {half, from: x.from, to: at} : {half, from: at, to: x.to});
}
/* drag over the speaker's wave to choose a part; a click plays from there and gives the whole sentence back */
function shDrag(c) {
  let from = null;
  const at = e => shAt(e, SH.spk);
  const move = e => { if (from === null || !SH.spk) return; const t = at(e), a = Math.min(from, t), b = Math.max(from, t); if (b - a > .15) shPart({from: a, to: b}); };
  c.onpointerdown = e => { if (!SH.spk || SH.spk.silent || SH.state !== 'idle') return; shQuiet(); from = at(e); shPart(null); try { c.setPointerCapture(e.pointerId); } catch { } };
  c.onpointermove = move; c.onpointercancel = () => { from = null; };
  c.onpointerup = () => { if (from === null) return; const t = from; from = null; shPlay('spk', SH.part ? null : t); };
}
/* the speaker: the whole sentence, only the chosen part, or from `at` on */
function shSpeak(at = null) {
  const p = SH.part, b = $('#sh-spk'); shHeadsOn(); if ((!p && at === null) || !SH.url) return AU.play(SH.s.norwegian, LX.t, b);
  AU.stop(); b?.classList.add('playing'); const a = new Audio(SH.url); a.playbackRate = +P.rate || 1; AU.el = a;
  return new Promise(res => {
    let iv = 0; const end = () => { clearInterval(iv); if (!AU.el || AU.el === a) b?.classList.remove('playing'); res(); };
    a.onended = a.onpause = a.onerror = end;
    a.onloadedmetadata = () => { if (AU.el !== a) return end(); a.currentTime = at ?? p.from; a.play().catch(end); if (p) iv = setInterval(() => { if (a.currentTime >= p.to) a.pause(); }, 15); };
  });
}
async function shLoop() {
  if (SH.state === 'loop') { SH.turn = null; shQuiet(); return shState('idle'); }
  if (SH.state !== 'idle') return;
  shQuiet(); const g = SH.gen, t = SH.turn = {}, mine = () => shHere(g) && SH.turn === t; shState('loop', 'Listen and speak along. Press Loop again to stop.');
  while (mine()) { const t0 = performance.now(); await shSpeak(); if (mine()) await sleep(performance.now() - t0 < 200 ? 1500 : 600); }
}
/* my own voice, without the silence around it */
function shMine(at = SH.me.from) {
  const x = SH.me, c = shCtx(), n = SH.src = c.createBufferSource(), b = $('#sh-me'); n.buffer = x.buf; n.connect(c.destination); b?.classList.add('playing');
  return new Promise(res => { n.onended = () => { b?.classList.remove('playing'); if (SH.src === n) SH.src = null; res(); }; n.start(0, at, x.to - at); SH.from = at; SH.at = c.currentTime; shHeadsOn(); });
}
function shQuiet() { AU.stop(); const n = SH.src; SH.src = null; if (n) try { n.stop(); } catch { } }
async function shPlay(what, at = null) {
  if (SH.state !== 'idle' || (what !== 'spk' && !SH.me)) return;
  shQuiet(); const g = SH.gen, t = SH.turn = {};
  if (what !== 'me') await shSpeak(at);
  if (what !== 'spk' && shHere(g) && SH.turn === t && SH.state === 'idle') { if (what === 'both') await new Promise(r => setTimeout(r, 250)); if (shHere(g) && SH.turn === t && SH.state === 'idle') await shMine(what === 'me' && at !== null ? at : undefined); }
}

/* ---------- recording ---------- */
/* everything off: called when the card or the page changes. The microphone stays open a little for the next card. */
function shStop() { SH.gen++; SH.turn = null; SH.off?.(true, true); if (MIC.now) micLater(); if (SH.src) shQuiet(); SH.state = 'idle'; SH.me = null; }
const shRound = () => +P.shRounds > 1 ? `Round ${SH.round} of ${P.shRounds}. ` : '';
const shNext = () => !!P.shNext && !shInline();                          /* after an answer there is no next sentence: it must be graded first */
const shAuto = () => +P.shRounds > 1 || shNext(), shMore = () => SH.round < (+P.shRounds || 1) || shNext();
/* one press: listen, speak, hear yourself; with Rounds again and again, with Hands-free also the next sentences */
async function shRecord() {
  if (SH.state !== 'idle') return shOnce();
  const g = SH.gen;
  for (SH.round = 1; ; SH.round++) {
    if (!await shOnce() || !shHere(g) || SH.state !== 'mine') return;
    const t = SH.turn, k = SH.words, mine = () => shHere(g) && SH.turn === t && SH.state === 'mine';
    if (k?.wait) { shSay('Checking your words…'); await Promise.race([k.wait, sleep(20000)]); if (!mine()) return; shSay(shCompare()); }
    await sleep(k?.words ? 2500 : 500); if (!mine()) return;               /* time to read it */
    if (SH.round < (+P.shRounds || 1)) { SH.state = 'idle'; continue; }
    if (!shNext()) return shState('idle');
    if (SES.i + 1 >= SES.queue.length) { micLater(); return shState('idle', 'That was the last sentence.'); }
    SH.run = true; try { ACT.skip(); } finally { SH.run = false; } return;   /* the new card starts by itself (drawShadow) */
  }
}
/* true: something was recorded and played, and nobody stopped it */
async function shOnce() {
  if (SH.state === 'ask') return;
  if (SH.state !== 'idle') { if (SH.off) return void SH.off(); SH.turn = null; shQuiet(); if (MIC.now) micLater(); return shState('idle'); }     /* stop */
  if (!micCan()) return shSay('This browser cannot record here. Open the app at 127.0.0.1 in a current Chrome, Edge, Firefox or Safari.', true);
  shQuiet(); const g = SH.gen, t = SH.turn = {}, mine = () => shHere(g) && SH.turn === t, together = !!P.shTogether;
  shState('ask', 'Opening the microphone…');
  try { await micOn(together); }
  catch (e) { if (mine()) { shState('idle'); shSay(MIC_ERR[e.name] || 'The microphone could not be opened: ' + e.message, true); } return; }
  if (!mine()) return micLater();
  if (!together) { shState('listen', shRound() + 'Listen…'); await shSpeak(); if (!mine()) return; }
  if (!MIC.now) { shState('idle'); return shSay('The microphone was disconnected.', true); }
  const x = SH.spk, s = x && !x.silent ? shPiece() : null, auto = shAuto(), rate = +P.rate || 1;
  const say = (s ? s.to - s.from : Math.max(2, SH.s.norwegian.length / 12)) / rate * 1000;
  SH.me = null; SH.words = null; shShowWords();
  shState('rec', shRound() + (together ? 'Speak along with the speaker…' : auto || P.shEnds ? 'Your turn: speak now. It stops by itself when you are silent.' : 'Your turn: speak now. Press the button when you are done.'));
  /* the silence that ends it: 1 s, or longer than the longest pause of the speaker */
  const me = await micTake({ends: auto || !!P.shEnds, auto, say, quiet: Math.min(3000, Math.max(1000, (x?.pause || 0) / rate * 1000 + 500)), along: together ? shSpeak() : null});
  if (me === undefined || !mine()) return void micLater();
  AU.stop(); shDraw();
  if (!me) { micLater(); shState('idle'); return shSay('Nothing was heard. Check that the right microphone is chosen, then try again.', true); }
  me.f0 = shPitch(me); SH.me = me; shCheckTake(); const more = shMore(); shState(more ? 'mine' : 'idle', shRound() + shCompare()); shDraw();
  if (!more) { micLater(); shPlay('me'); return true; }
  await shMine(); return mine() && SH.state === 'mine';
}
const shKey = k => { if (k === ' ' || k === 'enter') shRecord(); else if (k === 'r') shPlay('spk'); else if (k === 'm') shPlay('me'); else if (k === 'b') shPlay('both'); else if (k === 'l') shLoop(); else if (k === 'k') $('#shcheck').click(); else return SH.state !== 'idle' && k === 'e'; return true; };

Object.assign(ACT, {
  'sh-rec': () => shRecord(),
  'sh-play': b => shPlay(b.dataset.v),
  'sh-both': () => shPlay('both'),
  'sh-loop': () => shLoop(),
  'sh-part': b => { if (SH.state !== 'idle') return; shQuiet(); if (b.dataset.v) { shHalf(b.dataset.v); shPlay('spk'); } else shPart(null); },
  'sh-melody': b => { P.shMelody = P.shMelody === false; savePrefs(); b.classList.toggle('on', P.shMelody); b.setAttribute('aria-pressed', P.shMelody); shDraw(); },
  'sh-how': b => { if (SH.state !== 'idle') return; P.shTogether = !!b.dataset.v; savePrefs(); $$('[data-act=sh-how]').forEach(x => { const on = !!x.dataset.v === P.shTogether; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); }); shState('idle'); },
  'sh-hide': b => { P.shHide = !P.shHide; savePrefs(); $('#shtext').classList.toggle('veil', P.shHide); $('span', b).textContent = P.shHide ? 'Show text' : 'Hide text'; }
});
CHG['sh-rate'] = el => { P.rate = +el.value; savePrefs(); shDraw(); };
window.addEventListener('hashchange', () => { if (!location.hash.includes('practice')) { shStop(); micOff(); } });
window.addEventListener('resize', () => { if ($('#shadow')) shDraw(); });
