'use strict';
/* Shadowing: hear a sentence, say it yourself, then compare the two recordings.
   The microphone is used only while recording. A recording stays in the memory of this page: it is never sent to
   the server or saved, and it is gone when the card changes.
   Needs: practice_session.js, audio.js */
const SH = {gen: 0, s: null, state: 'idle', spk: null, me: null, part: null, round: 0, stream: null, rec: null, src: null, ctx: null, off: null};
const SH_MAX = 20;                                                /* seconds, the longest recording of a short sentence */
const shHere = g => g === SH.gen && !!$('#shadow');
const shCtx = () => { SH.ctx = SH.ctx || new (window.AudioContext || window.webkitAudioContext)(); SH.ctx.resume?.(); return SH.ctx; };

/* ---------- the card ---------- */
function drawShadow(s) {
  shStop(); if (SH.url) URL.revokeObjectURL(SH.url); Object.assign(SH, {s, spk: null, me: null, part: null, url: null}); const g = SH.gen, tog = P.shTogether;
  $('#shadow').innerHTML = `<span class="q-label">Listen, then say it the same way</span>
    <div class="shtext ${P.shHide ? 'veil' : ''}" id="shtext"><div class="q-text no" ${tAttr()}>${nwords(s.norwegian)}</div>${trOf(s) ? `<div class="q-en" ${sAttr()}>${esc(trOf(s))}</div>` : ''}</div>
    <div class="shset"><div class="seg" role="group" aria-label="When to speak"><button class="${tog ? '' : 'on'}" data-act="sh-how" data-v="" aria-pressed="${!tog}">After the speaker</button><button class="${tog ? 'on' : ''}" data-act="sh-how" data-v="1" aria-pressed="${!!tog}">Together</button></div>
      <button class="btn sm ghost" data-act="sh-hide">${ic('eye', 16)} <span>${P.shHide ? 'Show text' : 'Hide text'}</span></button>
      <label class="shrate">Speed <select data-chg="sh-rate">${[...new Set([.6, .75, .9, 1, 1.15, +P.rate || 1])].sort().map(r => `<option value="${r}" ${r === (+P.rate || 1) ? 'selected' : ''}>${r}×</option>`).join('')}</select></label>
      <label class="shrate" title="Record several times in a row without touching anything">Rounds <select data-chg="pref" data-k="shRounds" data-num="1">${[1, 3, 5, 10].map(r => `<option value="${r}" ${r === (+P.shRounds || 1) ? 'selected' : ''}>${r}</option>`).join('')}</select></label></div>
    <div class="shrows">
      ${[['spk', 'Speaker', 'R'], ['me', 'You', 'M']].map(([k, n, key]) => `<div class="shrow ${k}"><button class="icon-btn" id="sh-${k}" data-act="sh-play" data-v="${k}" title="Play ${n === 'You' ? 'your voice' : 'the speaker'} (${key})" aria-label="Play ${n === 'You' ? 'your voice' : 'the speaker'}" ${k === 'me' ? 'disabled' : ''}>${ic('play', 18)}</button><b>${n}</b><canvas id="shw-${k}" role="img" aria-label="Sound wave" ${k === 'spk' ? 'title="Drag over the wave to practise only this part; click for the whole sentence"' : ''}></canvas><span class="shdur" id="shd-${k}"></span></div>`).join('')}
      <div class="shtools"><div class="seg" id="shparts" role="group" aria-label="Which part" hidden>${[['', 'Whole'], ['a', 'First half'], ['b', 'Second half']].map(p => `<button data-act="sh-part" data-v="${p[0]}">${p[1]}</button>`).join('')}</div>
        <button class="btn sm ghost" id="shloop" data-act="sh-loop" title="Play the speaker again and again (L)" aria-pressed="false">${ic('rotate', 15)} Loop</button>
        <button class="btn sm ghost ${P.shMelody === false ? '' : 'on'}" data-act="sh-melody" aria-pressed="${P.shMelody !== false}" title="The line shows how high the voice is. In your row the dotted line is the speaker, stretched to your length.">${ic('wave', 15)} Melody</button></div></div>
    <div class="shctl"><button class="shrec" id="shrec" data-act="sh-rec">${ic('mic', 30)}</button><button class="btn" id="shboth" data-act="sh-both" disabled>${ic('headphones', 16)} Hear both <kbd>B</kbd></button></div>
    <p class="muted shmsg" id="shmsg" role="status"></p>
    <div class="grade"><button class="btn bad lg" data-act="grade" data-v="0">${ic('x', 18)} Not yet <kbd>2</kbd></button><button class="btn ok lg" data-act="grade" data-v="1">${ic('check', 18)} Got it <kbd>1</kbd></button></div>
    <button class="btn ghost" data-act="skip">${ic('skip', 16)} Skip</button>`;
  markWords($('#shadow')); shState('idle'); shDraw(); shDrag($('#shw-spk'));
  shLoad(s, g);
  if (P.autoplay) shPlay('spk');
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
/* {buf, from, to}: a decoded sound and where the voice in it starts and ends */
function shTrim(buf) {
  const d = buf.getChannelData(0), n = Math.floor(buf.sampleRate / 100), lv = [];
  for (let i = 0; i + n <= d.length; i += n) { let e = 0; for (let j = i; j < i + n; j++) e += d[j] * d[j]; lv.push(Math.sqrt(e / n)); }
  const top = lv.reduce((a, b) => Math.max(a, b), 0), min = Math.max(top * .08, .003), a = lv.findIndex(x => x > min);
  if (a < 0) return {buf, from: 0, to: buf.duration, silent: true};
  let b = lv.length - 1; while (lv[b] <= min) b--;
  return {buf, from: Math.max(0, a / 100 - .08), to: Math.min(buf.duration, b / 100 + .15), silent: top < .006};
}
async function shLoad(s, g) {
  try {
    const r = await fetch(AU.src(s.norwegian, LX.t, P.engine === 'browser')); if (!r.ok) return;     /* a browser voice cannot be drawn */
    const blob = await r.blob(), buf = await shCtx().decodeAudioData(await blob.arrayBuffer()); if (!shHere(g)) return;
    SH.spk = shTrim(buf); SH.spk.f0 = shPitch(SH.spk); SH.url = URL.createObjectURL(blob); $('#shparts').hidden = SH.spk.silent || SH.spk.to - SH.spk.from < 1; shPart(null);
  } catch { }
}
/* how long a sound lasts as it is heard: the speaker can be slowed down */
const shLen = k => { const x = SH[k]; return x ? (x.to - x.from) / (k === 'spk' ? +P.rate || 1 : 1) : 0; };
function shDraw() {
  const long = Math.max(shLen('spk'), shLen('me')), line = P.shMelody !== false;                   /* both on the same time scale */
  for (const k of ['spk', 'me']) {
    const c = $('#shw-' + k), x = SH[k]; if (!c) continue;
    const dpr = window.devicePixelRatio || 1, w = c.width = Math.max(40, c.clientWidth * dpr), h = c.height = Math.max(20, c.clientHeight * dpr), g = c.getContext('2d');
    g.fillStyle = getComputedStyle(c).color; $('#shd-' + k).textContent = x ? shLen(k).toFixed(1) + ' s' : '';
    const bar = 3 * dpr, gap = 2 * dpr;
    if (!x) { g.globalAlpha = .25; for (let i = 0; i < w; i += bar + gap) g.fillRect(i, h / 2 - dpr, bar, 2 * dpr); continue; }
    const wide = x.wide = w * shLen(k) / long, d = x.buf.getChannelData(0), n = Math.max(1, Math.floor(wide / (bar + gap))), a = Math.floor(x.from * x.buf.sampleRate), step = (x.to - x.from) * x.buf.sampleRate / n, pk = [];
    for (let i = 0; i < n; i++) { let m = 0; for (let j = Math.floor(a + i * step), e = Math.min(d.length, Math.floor(a + (i + 1) * step)); j < e; j += 4) m = Math.max(m, Math.abs(d[j])); pk.push(m); }
    const top = Math.max(...pk) || 1, p = k === 'spk' && SH.part, at = i => x.from + (i + .5) / n * (x.to - x.from);
    pk.forEach((v, i) => { const y = Math.max(2 * dpr, v / top * h * .94); g.globalAlpha = (line ? .38 : 1) * (p && (at(i) < p.from || at(i) > p.to) ? .35 : 1); g.fillRect(i * (bar + gap), (h - y) / 2, bar, y); });
    g.globalAlpha = 1;
    if (!line) continue;
    const ink = getComputedStyle($('#shadow')).color;
    if (k === 'me' && SH.spk?.f0) { const s = SH.part || SH.spk; shLine(g, SH.spk, s.from, s.to, wide, h, dpr, ink, true); }
    shLine(g, x, x.from, x.to, wide, h, dpr, ink, false);
  }
}
/* the melody from `from` to `to`, drawn over `wide` pixels: 0 is the usual height of that voice, so a low and a high voice can be compared */
function shLine(g, x, from, to, wide, h, dpr, color, dots) {
  if (!x.f0) return; g.save(); g.strokeStyle = color; g.lineWidth = (dots ? 1.5 : 2.2) * dpr; g.globalAlpha = dots ? .6 : 1; g.lineJoin = g.lineCap = 'round'; if (dots) g.setLineDash([dpr, 4 * dpr]);
  let up = false; g.beginPath();
  for (const [t, v] of x.f0) { if (t < from || t > to || v === null) { up = false; continue; }
    const px = (t - from) / (to - from) * wide, y = h / 2 - Math.max(-9, Math.min(9, v)) / 9 * h * .44; up ? g.lineTo(px, y) : g.moveTo(px, y); up = true; }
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
function shPauses(x, from = x.from, to = x.to) {
  const d = x.buf.getChannelData(0), sr = x.buf.sampleRate, n = Math.floor(sr / 50), lv = [];
  for (let i = Math.floor(from * sr); i + n <= Math.min(d.length, to * sr); i += n) { let e = 0; for (let j = i; j < i + n; j++) e += d[j] * d[j]; lv.push(Math.sqrt(e / n)); }
  const min = lv.reduce((p, q) => Math.max(p, q), 0) * .06; let run = 0, count = 0, begun = false;
  for (const v of lv) { if (v > min) { if (begun && run >= 14) count++; run = 0; begun = true; } else run++; }                /* 14 x 20 ms */
  return count;
}
/* what can be measured without judging the pronunciation: speed and pauses */
function shCompare() {
  const me = SH.me, sp = SH.spk; if (!me || !sp || sp.silent) return 'Record again as often as you like. Nothing is saved.';
  const s = SH.part || sp, rate = +P.rate || 1, a = me.to - me.from, b = (s.to - s.from) / rate, r = a / b, pm = shPauses(me), ps = shPauses(sp, s.from, s.to), t = n => n === 1 ? 'once' : n === 2 ? 'twice' : n + ' times';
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
/* drag over the speaker's wave to choose a part; a click gives the whole sentence back */
function shDrag(c) {
  let from = null;
  const at = e => { const x = SH.spk, r = c.getBoundingClientRect(), wide = x.wide / (window.devicePixelRatio || 1); return x.from + Math.max(0, Math.min(1, (e.clientX - r.left) / wide)) * (x.to - x.from); };
  const move = e => { if (from === null || !SH.spk) return; const t = at(e), a = Math.min(from, t), b = Math.max(from, t); if (b - a > .15) shPart({from: a, to: b}); };
  c.onpointerdown = e => { if (!SH.spk || SH.spk.silent || SH.state !== 'idle') return; shQuiet(); from = at(e); shPart(null); try { c.setPointerCapture(e.pointerId); } catch { } };
  c.onpointermove = move; c.onpointercancel = () => { from = null; };
  c.onpointerup = () => { if (from === null) return; from = null; if (SH.part) shPlay('spk'); };
}
/* the speaker: the whole sentence, or only the chosen part */
function shSpeak() {
  const p = SH.part, b = $('#sh-spk'); if (!p || !SH.url) return AU.play(SH.s.norwegian, LX.t, b);
  AU.stop(); b?.classList.add('playing'); const a = new Audio(SH.url); a.playbackRate = +P.rate || 1; AU.el = a;
  return new Promise(res => {
    let iv = 0; const end = () => { clearInterval(iv); b?.classList.remove('playing'); res(); };
    a.onended = a.onpause = a.onerror = end;
    a.onloadedmetadata = () => { if (AU.el !== a) return end(); a.currentTime = p.from; a.play().catch(end); iv = setInterval(() => { if (a.currentTime >= p.to) a.pause(); }, 15); };
  });
}
async function shLoop() {
  if (SH.state === 'loop') { SH.turn = null; shQuiet(); return shState('idle'); }
  if (SH.state !== 'idle') return;
  shQuiet(); const g = SH.gen, t = SH.turn = {}, mine = () => shHere(g) && SH.turn === t; shState('loop', 'Listen and speak along. Press Loop again to stop.');
  while (mine()) { const t0 = performance.now(); await shSpeak(); if (mine()) await sleep(performance.now() - t0 < 200 ? 1500 : 600); }
}
/* my own voice, without the silence around it */
function shMine() {
  const x = SH.me, c = shCtx(), n = SH.src = c.createBufferSource(), b = $('#sh-me'); n.buffer = x.buf; n.connect(c.destination); b?.classList.add('playing');
  return new Promise(res => { n.onended = () => { b?.classList.remove('playing'); if (SH.src === n) SH.src = null; res(); }; n.start(0, x.from, x.to - x.from); });
}
function shQuiet() { AU.stop(); const n = SH.src; SH.src = null; if (n) try { n.stop(); } catch { } }
async function shPlay(what) {
  if (SH.state !== 'idle' || (what !== 'spk' && !SH.me)) return;
  shQuiet(); const g = SH.gen, t = SH.turn = {};
  if (what !== 'me') await shSpeak();
  if (what !== 'spk' && shHere(g) && SH.turn === t && SH.state === 'idle') { if (what === 'both') await new Promise(r => setTimeout(r, 250)); if (shHere(g) && SH.turn === t && SH.state === 'idle') await shMine(); }
}

/* ---------- recording ---------- */
const MIC_ERR = {NotAllowedError: 'The browser may not use the microphone. Allow it with the icon in the address bar, then press record again.', NotFoundError: 'No microphone was found. Connect one, then press record again.', NotReadableError: 'Another program is using the microphone. Close it, then press record again.'};
const shRelease = () => { SH.stream?.getTracks().forEach(t => t.stop()); SH.stream = null; };
/* everything off: called when the card or the page changes */
function shStop() { SH.gen++; SH.turn = null; SH.off?.(); shRelease(); if (SH.src) shQuiet(); SH.state = 'idle'; SH.me = null; }
const shRound = () => +P.shRounds > 1 ? `Round ${SH.round} of ${P.shRounds}. ` : '';
/* one press: listen, speak, hear yourself; with Rounds, again and again without touching anything */
async function shRecord() {
  if (SH.state !== 'idle') return shOnce();
  const g = SH.gen, n = Math.max(1, +P.shRounds || 1);
  for (SH.round = 1; SH.round <= n; SH.round++) {
    if (!await shOnce() || !shHere(g)) return;
    if (SH.round < n) { await sleep(500); if (!shHere(g) || SH.state !== 'mine') return; SH.state = 'idle'; }
  }
}
/* true: something was recorded and played, and nobody stopped it */
async function shOnce() {
  if (SH.state === 'ask') return;
  if (SH.state !== 'idle') { if (SH.off) return SH.off(true); SH.turn = null; shRelease(); shQuiet(); return shState('idle'); }     /* stop */
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return shSay('This browser cannot record here. Open the app at 127.0.0.1 in a current Chrome, Edge, Firefox or Safari.', true);
  shQuiet(); const g = SH.gen, t = SH.turn = {}, mine = () => shHere(g) && SH.turn === t, together = P.shTogether; SH.state = 'ask';
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: !!together, noiseSuppression: true, autoGainControl: true}}); }
  catch (e) { if (shHere(g)) { shState('idle'); shSay(MIC_ERR[e.name] || 'The microphone could not be opened: ' + e.message, true); } return; }
  if (!mine()) return stream.getTracks().forEach(x => x.stop());
  SH.stream = stream;
  if (!together) { shState('listen', shRound() + 'Listen…'); await shSpeak(); if (!mine()) return; }
  try { return await shTake(stream, g, together); } catch (e) { shRelease(); SH.off = null; if (shHere(g)) { shState('idle'); shSay('Recording did not work: ' + e.message, true); } }
}
async function shTake(stream, g, together) {
  const c = shCtx(), rec = new MediaRecorder(stream), parts = [], an = c.createAnalyser(), node = c.createMediaStreamSource(stream), data = new Float32Array(an.fftSize = 1024);
  node.connect(an); rec.ondataavailable = e => { if (e.data.size) parts.push(e.data); };
  let keep = true, heard = 0, last = 0, busy = together, floor = .004;
  const t0 = performance.now(), max = Math.max(SH_MAX, SH.spk ? SH.spk.buf.duration * 3 / (+P.rate || 1) : 0);
  shState('rec', shRound() + (together ? 'Speak along with the speaker…' : 'Your turn. It stops by itself when you are silent.'));
  const ended = new Promise(res => { rec.onstop = res; });
  SH.off = ok => { SH.off = null; keep = !!ok; if (rec.state !== 'inactive') rec.stop(); };
  rec.start();
  /* stop after a silence: 1.3 s once something was said, 6 s when nothing was */
  const iv = setInterval(() => {
    an.getFloatTimeDomainData(data); const lv = Math.sqrt(data.reduce((a, x) => a + x * x, 0) / data.length), now = (performance.now() - t0) / 1000;
    if (now < .25) floor = Math.max(floor, Math.min(lv * 1.8, .02));                                /* the noise of the room */
    else if (lv > floor * 1.6) { heard = heard || now; last = now; }
    $('#shrec')?.style.setProperty('--lv', Math.min(1, lv * 9).toFixed(2));
    if (now > max || (!busy && (heard ? now - last > 1.3 : now > 6))) SH.off?.(true);
  }, 60);
  if (together) shSpeak().then(() => { busy = false; last = (performance.now() - t0) / 1000; });
  try { await ended; } finally { clearInterval(iv); node.disconnect(); if (SH.stream === stream) shRelease(); else stream.getTracks().forEach(x => x.stop()); SH.off = null; }
  if (!keep || !shHere(g)) return;
  AU.stop();
  const buf = await c.decodeAudioData(await new Blob(parts, {type: rec.mimeType}).arrayBuffer()); if (!shHere(g)) return;
  const x = shTrim(buf); if (x.silent) { shState('idle'); return shSay('Nothing was heard. Check that the right microphone is chosen, then try again.', true); }
  x.f0 = shPitch(x); SH.me = x; const t = SH.turn, more = SH.round < (+P.shRounds || 1); shState(more ? 'mine' : 'idle', shCompare()); shDraw();
  if (!more) { shPlay('me'); return true; }
  await shMine(); return shHere(g) && SH.turn === t && SH.state === 'mine';
}
const shKey = k => { if (k === ' ' || k === 'enter') shRecord(); else if (k === 'r') shPlay('spk'); else if (k === 'm') shPlay('me'); else if (k === 'b') shPlay('both'); else if (k === 'l') shLoop(); else return SH.state !== 'idle' && k === 'e'; return true; };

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
window.addEventListener('hashchange', () => { if (!location.hash.includes('practice')) shStop(); });
window.addEventListener('resize', () => { if ($('#shadow')) shDraw(); });
