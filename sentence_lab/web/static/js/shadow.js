'use strict';
/* Shadowing: hear a sentence, say it yourself, then compare the two recordings.
   The microphone is used only while recording. A recording stays in the memory of this page: it is never sent to
   the server or saved, and it is gone when the card changes.
   Needs: practice_session.js, audio.js */
const SH = {gen: 0, s: null, state: 'idle', spk: null, me: null, stream: null, rec: null, src: null, ctx: null, off: null};
const SH_MAX = 20;                                                /* seconds, the longest recording of a short sentence */
const shHere = g => g === SH.gen && !!$('#shadow');
const shCtx = () => { SH.ctx = SH.ctx || new (window.AudioContext || window.webkitAudioContext)(); SH.ctx.resume?.(); return SH.ctx; };

/* ---------- the card ---------- */
function drawShadow(s) {
  shStop(); Object.assign(SH, {s, spk: null, me: null}); const g = SH.gen, tog = P.shTogether;
  $('#shadow').innerHTML = `<span class="q-label">Listen, then say it the same way</span>
    <div class="shtext ${P.shHide ? 'veil' : ''}" id="shtext"><div class="q-text no" ${tAttr()}>${nwords(s.norwegian)}</div>${trOf(s) ? `<div class="q-en" ${sAttr()}>${esc(trOf(s))}</div>` : ''}</div>
    <div class="shset"><div class="seg" role="group" aria-label="When to speak"><button class="${tog ? '' : 'on'}" data-act="sh-how" data-v="" aria-pressed="${!tog}">After the speaker</button><button class="${tog ? 'on' : ''}" data-act="sh-how" data-v="1" aria-pressed="${!!tog}">Together</button></div>
      <button class="btn sm ghost" data-act="sh-hide">${ic('eye', 16)} <span>${P.shHide ? 'Show text' : 'Hide text'}</span></button>
      <label class="shrate">Speed <select data-chg="pref" data-k="rate" data-num="1">${[...new Set([.6, .75, .9, 1, 1.15, +P.rate || 1])].sort().map(r => `<option value="${r}" ${r === (+P.rate || 1) ? 'selected' : ''}>${r}×</option>`).join('')}</select></label></div>
    <div class="shrows">
      ${[['spk', 'Speaker', 'R'], ['me', 'You', 'M']].map(([k, n, key]) => `<div class="shrow ${k}"><button class="icon-btn" id="sh-${k}" data-act="sh-play" data-v="${k}" title="Play ${n === 'You' ? 'your voice' : 'the speaker'} (${key})" aria-label="Play ${n === 'You' ? 'your voice' : 'the speaker'}" ${k === 'me' ? 'disabled' : ''}>${ic('play', 18)}</button><b>${n}</b><canvas id="shw-${k}" role="img" aria-label="Sound wave"></canvas><span class="shdur" id="shd-${k}"></span></div>`).join('')}</div>
    <div class="shctl"><button class="shrec" id="shrec" data-act="sh-rec">${ic('mic', 30)}</button><button class="btn" id="shboth" data-act="sh-both" disabled>${ic('headphones', 16)} Hear both <kbd>B</kbd></button></div>
    <p class="muted shmsg" id="shmsg" role="status"></p>
    <div class="grade"><button class="btn bad lg" data-act="grade" data-v="0">${ic('x', 18)} Not yet <kbd>2</kbd></button><button class="btn ok lg" data-act="grade" data-v="1">${ic('check', 18)} Got it <kbd>1</kbd></button></div>
    <button class="btn ghost" data-act="skip">${ic('skip', 16)} Skip</button>`;
  markWords($('#shadow')); shState('idle'); shDraw();
  shLoad(s, g);
  if (P.autoplay) shPlay('spk');
}
const shSay = (t, bad) => { const m = $('#shmsg'); if (m) { m.textContent = t; m.classList.toggle('w-extra', !!bad); } };
function shState(st, msg) {
  SH.state = st; const b = $('#shrec'); if (!b) return;
  const on = st === 'rec' || st === 'listen';
  b.classList.toggle('on', st === 'rec'); b.classList.toggle('wait', st === 'listen'); b.style.setProperty('--lv', 0);
  b.innerHTML = ic(on ? 'stop' : 'mic', 30); b.title = on ? 'Stop (Space)' : 'Record (Space)'; b.setAttribute('aria-label', on ? 'Stop' : 'Record your voice');
  $('#shboth').disabled = !SH.me || on; $('#sh-me').disabled = !SH.me || on; $('#sh-spk').disabled = on;
  shSay(msg || (SH.me ? 'Record again as often as you like. Nothing is saved.' : P.shTogether ? 'Press record and speak with the speaker. Use headphones, so only your voice is recorded.' : 'Press record: the speaker goes first, then it is your turn.'));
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
    const buf = await shCtx().decodeAudioData(await r.arrayBuffer()); if (shHere(g)) { SH.spk = shTrim(buf); shDraw(); }
  } catch { }
}
function shDraw() {
  const long = Math.max(...['spk', 'me'].map(k => SH[k] ? SH[k].to - SH[k].from : 0));            /* both on the same time scale */
  for (const k of ['spk', 'me']) {
    const c = $('#shw-' + k), x = SH[k]; if (!c) continue;
    const dpr = window.devicePixelRatio || 1, w = c.width = Math.max(40, c.clientWidth * dpr), h = c.height = Math.max(20, c.clientHeight * dpr), g = c.getContext('2d');
    g.fillStyle = getComputedStyle(c).color; $('#shd-' + k).textContent = x ? (x.to - x.from).toFixed(1) + ' s' : '';
    const bar = 3 * dpr, gap = 2 * dpr;
    if (!x) { g.globalAlpha = .25; for (let i = 0; i < w; i += bar + gap) g.fillRect(i, h / 2 - dpr, bar, 2 * dpr); continue; }
    const d = x.buf.getChannelData(0), n = Math.max(1, Math.floor(w * (x.to - x.from) / long / (bar + gap))), a = Math.floor(x.from * x.buf.sampleRate), step = (x.to - x.from) * x.buf.sampleRate / n, pk = [];
    for (let i = 0; i < n; i++) { let m = 0; for (let j = Math.floor(a + i * step), e = Math.min(d.length, Math.floor(a + (i + 1) * step)); j < e; j += 4) m = Math.max(m, Math.abs(d[j])); pk.push(m); }
    const top = Math.max(...pk) || 1;
    pk.forEach((p, i) => { const y = Math.max(2 * dpr, p / top * h * .94); g.fillRect(i * (bar + gap), (h - y) / 2, bar, y); });
  }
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
  if (what !== 'me') await AU.play(SH.s.norwegian, LX.t, $('#sh-spk'));
  if (what !== 'spk' && shHere(g) && SH.turn === t && SH.state === 'idle') { if (what === 'both') await new Promise(r => setTimeout(r, 250)); if (shHere(g) && SH.turn === t && SH.state === 'idle') await shMine(); }
}

/* ---------- recording ---------- */
const MIC_ERR = {NotAllowedError: 'The browser may not use the microphone. Allow it with the icon in the address bar, then press record again.', NotFoundError: 'No microphone was found. Connect one, then press record again.', NotReadableError: 'Another program is using the microphone. Close it, then press record again.'};
const shRelease = () => { SH.stream?.getTracks().forEach(t => t.stop()); SH.stream = null; };
/* everything off: called when the card or the page changes */
function shStop() { SH.gen++; SH.turn = null; SH.off?.(); shRelease(); if (SH.src) shQuiet(); SH.state = 'idle'; SH.me = null; }
async function shRecord() {
  if (SH.state === 'ask') return;
  if (SH.state !== 'idle') { if (SH.off) return SH.off(true); SH.turn = null; shRelease(); shQuiet(); return shState('idle'); }     /* stop */
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return shSay('This browser cannot record here. Open the app at 127.0.0.1 in a current Chrome, Edge, Firefox or Safari.', true);
  shQuiet(); const g = SH.gen, t = SH.turn = {}, mine = () => shHere(g) && SH.turn === t, together = P.shTogether; SH.state = 'ask';
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: !!together, noiseSuppression: true, autoGainControl: true}}); }
  catch (e) { if (shHere(g)) { shState('idle'); shSay(MIC_ERR[e.name] || 'The microphone could not be opened: ' + e.message, true); } return; }
  if (!mine()) return stream.getTracks().forEach(x => x.stop());
  SH.stream = stream;
  if (!together) { shState('listen', 'Listen…'); await AU.play(SH.s.norwegian, LX.t, $('#sh-spk')); if (!mine()) return; }
  try { await shTake(stream, g, together); } catch (e) { shRelease(); SH.off = null; if (shHere(g)) { shState('idle'); shSay('Recording did not work: ' + e.message, true); } }
}
async function shTake(stream, g, together) {
  const c = shCtx(), rec = new MediaRecorder(stream), parts = [], an = c.createAnalyser(), node = c.createMediaStreamSource(stream), data = new Float32Array(an.fftSize = 1024);
  node.connect(an); rec.ondataavailable = e => { if (e.data.size) parts.push(e.data); };
  let keep = true, heard = 0, last = 0, busy = together, floor = .004;
  const t0 = performance.now(), max = Math.max(SH_MAX, SH.spk ? SH.spk.buf.duration * 3 / (+P.rate || 1) : 0);
  shState('rec', together ? 'Speak along with the speaker…' : 'Your turn. It stops by itself when you are silent.');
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
  if (together) AU.play(SH.s.norwegian, LX.t, $('#sh-spk')).then(() => { busy = false; last = (performance.now() - t0) / 1000; });
  try { await ended; } finally { clearInterval(iv); node.disconnect(); if (SH.stream === stream) shRelease(); else stream.getTracks().forEach(x => x.stop()); SH.off = null; }
  if (!keep || !shHere(g)) return;
  AU.stop();
  const buf = await c.decodeAudioData(await new Blob(parts, {type: rec.mimeType}).arrayBuffer()); if (!shHere(g)) return;
  const x = shTrim(buf); if (x.silent) { shState('idle'); return shSay('Nothing was heard. Check that the right microphone is chosen, then try again.', true); }
  SH.me = x; shState('idle'); shDraw(); shPlay('me');
}
const shKey = k => { if (k === ' ' || k === 'enter') shRecord(); else if (k === 'r') shPlay('spk'); else if (k === 'm') shPlay('me'); else if (k === 'b') shPlay('both'); else return SH.state !== 'idle' && k === 'e'; return true; };

Object.assign(ACT, {
  'sh-rec': () => shRecord(),
  'sh-play': b => shPlay(b.dataset.v),
  'sh-both': () => shPlay('both'),
  'sh-how': b => { if (SH.state !== 'idle') return; P.shTogether = !!b.dataset.v; savePrefs(); $$('[data-act=sh-how]').forEach(x => { const on = !!x.dataset.v === P.shTogether; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); }); shState('idle'); },
  'sh-hide': b => { P.shHide = !P.shHide; savePrefs(); $('#shtext').classList.toggle('veil', P.shHide); $('span', b).textContent = P.shHide ? 'Show text' : 'Hide text'; }
});
window.addEventListener('hashchange', () => { if (!location.hash.includes('practice')) shStop(); });
window.addEventListener('resize', () => { if ($('#shadow')) shDraw(); });
