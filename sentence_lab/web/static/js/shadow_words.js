'use strict';
/* Shadowing, "Check my words": Whisper (a program on this computer, see speech.py) writes down the recording, and that is compared
   with the sentence. Whisper gets only the sound, never the sentence, or it would "hear" what it expects.
   Needs: lang.js, ui.js; uses SH and P of shadow.js */
const shModel = () => P.shModel || '';
const shAsk = async (x, from, to, want) => (await api('speech/check', {method: 'POST', body: {model: shModel(), lang: LX.t, digits: /\p{N}/u.test(want), pcm: await shPcm(x, from, to)}})).text;
/* a piece of a sound as base64 of 16 kHz 16-bit samples */
async function shPcm(x, from, to) {
  const c = new OfflineAudioContext(1, Math.max(1, Math.ceil((to - from) * 16000)), 16000), n = c.createBufferSource(); n.buffer = x.buf; n.connect(c.destination); n.start(0, from, to - from);
  const b = new Uint8Array(Int16Array.from((await c.startRendering()).getChannelData(0), v => Math.max(-1, Math.min(1, v)) * 32767).buffer);
  let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
  return btoa(s);
}
/* loads the model in the background and fills the list; false = something is missing on this computer */
async function shWarm() {
  try {
    const d = await api('speech/warm', {method: 'POST', body: {model: shModel()}}), s = $('#shmodel');
    if (s) { s.innerHTML = d.models.map(m => `<option ${m === d.model ? 'selected' : ''}>${esc(m)}</option>`).join(''); s.hidden = d.models.length < 2; }
    return true;
  } catch { return false; }
}
/* what is missing and how to get it */
async function shHelp() {
  let d; try { d = await api('speech'); } catch (e) { return toast(e.message, 'bad'); }
  if (d.package && d.models.length) return toast('Whisper could not be reached. Turn on “Check my words” again.', 'bad');
  const py = `"${d.python}"`, cmd = t => `<pre class="cmd">${esc(t)}</pre>`;
  return modal({title: 'Check my words needs Whisper', body: `<p>Whisper is a free program that writes down what you say. It runs on your own computer, so your voice is not sent to the internet. Everything else in Shadowing works without it.</p>
    ${d.package ? '' : `<p>1. Install it: type this in a terminal.</p>${cmd(`${py} -m pip install faster-whisper`)}`}
    ${d.models.length ? '' : `<p>${d.package ? '' : '2. '}Get a model: type one of these in the folder of the app. <b>small</b> (480 MB) is quick, <b>large-v3-turbo</b> (1.6 GB) hears better.</p>${cmd(`${py} run.py --get-model small`)}${cmd(`${py} run.py --get-model large-v3-turbo`)}<p class="hint">Or copy a folder with a faster-whisper model into ${esc(d.folder)}</p>`}
    <p>Then turn on “Check my words” again.</p>`, actions: [{label: 'Close', cls: 'primary'}]});
}

/* Whisper mishears some words even in the speaker's voice. Those cannot be judged in yours: they are shown grey, not red.
   For one part of a sentence this also tells which words belong to it. Gives {want, unclear}. */
const shHeardOf = new Map();
function shHeard() {
  const text = SH.s.norwegian, x = SH.spk, p = SH.part, key = JSON.stringify([S.db, LX.t, voiceParam(), shModel(), text, p && [p.from, p.to]]);
  if (!x || x.silent) return Promise.resolve({want: text, unclear: new Set()});
  if (!shHeardOf.has(key)) shHeardOf.set(key, (async () => {
    let d = shDiff(await shAsk(x, p ? p.from : x.from, p ? p.to : x.to, text), text).filter(w => w.w);
    if (p) { const hit = d.map((w, i) => w.t === 'good' || w.t === 'close' ? i : -1).filter(i => i >= 0); d = hit.length ? d.slice(hit[0], hit[hit.length - 1] + 1) : []; }
    return {want: p ? d.map(w => w.w).join(pieceGap()) : text, unclear: new Set(d.filter(w => w.t !== 'good').map(w => shNorm(w.w)))};
  })().catch(e => { shHeardOf.delete(key); throw e; }));
  return shHeardOf.get(key);
}
/* ahead of time, when a card opens: the model and the speaker's voice. Then only your voice is left to do. */
async function shAhead() {
  if (!P.shCheck) return; const g = SH.gen;
  if (!await shWarm()) { if (shHere(g)) { P.shCheck = false; savePrefs(); const c = $('#shcheck'); if (c) c.checked = false; shHelp(); } return; }
  await sleep(500); if (shHere(g) && SH.spk) shHeard().catch(() => {});
}
function shCheckTake() {
  if (!P.shCheck || !SH.me) return; const me = SH.me, k = SH.words = {};
  k.wait = (async () => {
    try {
      const {want, unclear} = await shHeard();
      if (!want) k.error = 'this part is too short to check.';
      else k.words = shDiff(await shAsk(me, me.from, me.to, want), want).map(x => x.w && x.t !== 'good' && unclear.has(shNorm(x.w)) ? {...x, t: 'unclear'} : x);
    } catch (e) { k.error = e.message; }
    k.wait = null; if (SH.words === k) shShowWords();
  })();
  shShowWords();
}

/* ---------- comparing: the words of the sentence in order, each with what was heard for it: [{t, w, h}]
   t = good | close (nearly right: "spisa" for "spiser") | wrong (h = '' when nothing was heard) | extra (only h) ---------- */
const shNorm = w => normTxt(w).replace(/ /g, '');
const shSplit = t => (LX.info(LX.t).spaces ? t.split(/\s+/) : window.Intl?.Segmenter ? [...new Intl.Segmenter(LX.t, {granularity: 'grapheme'}).segment(t)].map(x => x.segment) : [...t]).filter(shNorm);
function shLike(a, b) {                 /* 1 = the same letters, 0 = nothing in common (edit distance) */
  let row = Array.from({length: b.length + 1}, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const next = [i]; for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return 1 - row[b.length] / Math.max(a.length, b.length, 1);
}
function shDiff(heard, want) {
  const join = (a, b) => {              /* "student byen" and "studentbyen" are the same word */
    const have = new Set(b.map(shNorm)), out = [];
    for (let i = 0; i < a.length; i++) out.push(i + 1 < a.length && !have.has(shNorm(a[i])) && have.has(shNorm(a[i] + a[i + 1])) ? a[i] + a[++i] : a[i]);
    return out;
  };
  let h = shSplit(heard), w = shSplit(want); h = join(h, w); w = join(w, h);
  /* the cheapest way to lay the heard words under the wanted ones; similar words go together, a word left alone costs GAP */
  const GAP = .55, like = w.map(x => h.map(y => shLike(shNorm(x), shNorm(y)))), pair = (i, j) => like[i][j] === 1 ? 0 : .3 + .8 * (1 - like[i][j]);
  const C = Array.from({length: w.length + 1}, () => new Array(h.length + 1).fill(0));
  for (let i = w.length; i >= 0; i--) for (let j = h.length; j >= 0; j--)
    C[i][j] = i === w.length || j === h.length ? (w.length - i + h.length - j) * GAP : Math.min(C[i + 1][j + 1] + pair(i, j), C[i + 1][j] + GAP, C[i][j + 1] + GAP);
  const out = [], bare = x => x.replace(/^[\p{P}\p{S}]+|[\p{P}\p{S}]+$/gu, '');
  for (let i = 0, j = 0; i < w.length || j < h.length;) {
    if (i < w.length && j < h.length && Math.abs(C[i][j] - C[i + 1][j + 1] - pair(i, j)) < 1e-9) { const v = like[i][j]; out.push({t: v === 1 ? 'good' : v >= .5 ? 'close' : 'wrong', w: w[i++], h: bare(h[j++])}); }
    else if (j === h.length || (i < w.length && Math.abs(C[i][j] - C[i + 1][j] - GAP) < 1e-9)) out.push({t: 'wrong', w: w[i++], h: ''});
    else out.push({t: 'extra', h: bare(h[j++])});
  }
  return out;
}
function shShowWords() {
  const box = $('#shwords'), k = SH.words; if (!box) return;
  box.hidden = !k; if (!k) return;
  if (k.wait) return void (box.innerHTML = '<p class="muted shnote">Checking your words…</p>');
  if (k.error) return void (box.innerHTML = `<p class="muted shnote">Not checked: ${esc(k.error)}</p>`);
  const n = t => k.words.filter(x => x.t === t).length, good = n('good'), all = good + n('close') + n('wrong');
  const says = {good: 'Right', close: 'Nearly right', wrong: 'Wrong', unclear: 'Not judged', extra: 'Not in the sentence'};
  const word = x => `<span class="shw ${x.t}" title="${says[x.t]}${x.h && x.t !== 'good' ? '. Heard: ' + esc(x.h) : x.t === 'wrong' ? ': not heard' : ''}"><b>${x.w ? esc(x.w) : '+'}</b>${x.t === 'good' ? '' : `<small>${x.h ? esc(x.h) : '–'}</small>`}</span>`;
  const notes = [all && good === all && !n('extra') ? 'All words right' : all ? `${good} of ${all} words right` : '', n('unclear') ? 'Grey is not judged: Whisper misses it in the speaker’s voice too.' : ''].filter(Boolean);
  box.innerHTML = `<div class="shwant" ${tAttr()}>${k.words.map(word).join('')}</div><p class="muted shnote">${notes.join(' · ')}</p>`;
}
Object.assign(CHG, {
  'sh-check': async el => {
    P.shCheck = el.checked; savePrefs(); $('#shmodel').hidden = true;
    if (!el.checked) { SH.words = null; return shShowWords(); }
    if (SH.me) { if (await shWarm()) shCheckTake(); else shAhead(); } else shAhead();
  },
  'sh-model': el => { P.shModel = el.value; savePrefs(); if (SH.me) shCheckTake(); else shAhead(); }
});
