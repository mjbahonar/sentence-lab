'use strict';
/* Practice: say the answer instead of typing it, and Shadowing of the same sentence after the answer.
   Whisper on this computer writes down what was said (shadow_words.js). Only when it is not installed the speech recognition of
   the browser is used, which hears less well and in most browsers sends the voice to a server.
   Needs: practice_session.js (SES, cur, reveal), shadow_mic.js, shadow_words.js, shadow.js.
   SES.heard = the text of the last recording, SES.said = its sound. */
const SAY = {state: 'idle', show: false, kind: null};        /* state: idle | ask | rec | check; show: open the answer when the text is there */
const saySR = () => window.SpeechRecognition || window.webkitSpeechRecognition;
const sayCan = () => micCan() || !!saySR();
/* Listen: the sentence again, or (P.sayMeaning) what it means. Whisper has to be told which language it hears: it writes
   Norwegian down as English nonsense otherwise, and guessing goes wrong with short sentences and an accent. */
const sayLang = () => SES.cmode === 'listen' && LX.s && P.sayMeaning ? LX.s : LX.t;
const sayPick = () => !LX.s ? '' : `<div class="seg saypick" role="group" aria-label="Language you speak">${[['', LX.t, tName()], ['1', LX.s, sName()]].map(o => `<button class="${sayLang() === o[1] ? 'on' : ''}" aria-pressed="${sayLang() === o[1]}" data-act="say-lang" data-v="${o[0]}">${ic('mic', 14)} ${o[2]}</button>`).join('')}</div>`;
function sayPicked(b) {
  if (SAY.state !== 'idle' || SES.revealed) return;                       /* not while it listens or writes */
  P.sayMeaning = !!b.dataset.v; savePrefs(); $('.saypick').outerHTML = sayPick();
  SAY.kind = null;                                                        /* a model may know only one of the two languages */
  if (P.say) sayKind().then(k => { if (k === 'whisper') shWarm(sayLang()); });
  $('#ans')?.focus();
}
/* 'whisper' | 'browser' | 'none'; asked once, and again after the help was shown */
const sayKind = () => { const l = sayLang(); return SAY.kind || api('speech').then(d => d.package && d.models.some(m => !d.knows[m] || d.knows[m].includes(l)) && micCan(), () => false).then(w => { const k = w ? 'whisper' : saySR() ? 'browser' : 'none'; if (l === sayLang()) SAY.kind = k; return k; }); };      /* not when the language was changed meanwhile */

/* called when a card with the button was drawn */
async function sayReady() {
  sayState('idle'); const g = SH.gen, kind = await sayKind();
  if (g !== SH.gen || !$('#say')) return;
  if (kind === 'whisper') { if (P.say) shWarm(sayLang()); }                         /* used before: load the model ahead of time */
  else $('#sayhelp').hidden = false;
}
function sayState(st, msg) {
  SAY.state = st; if (st === 'idle') SAY.show = false;
  const b = $('#say'), m = $('#saymsg'); if (!b) return;
  const on = st === 'rec', big = b.classList.contains('shrec');
  b.classList.toggle('on', on); b.classList.toggle('wait', st === 'ask' || st === 'check'); b.style.setProperty('--lv', 0);
  $('#saywave').classList.toggle('on', on || st === 'check'); if (on || st === 'check') sayDraw();
  b.innerHTML = ic(on ? 'stop' : 'mic', big ? 28 : 20); b.title = on ? 'Stop' : 'Say your answer'; b.setAttribute('aria-label', b.title);
  const name = sayLang() === LX.t ? tName() : sName();
  m.textContent = msg ?? (SES.heard ? `Not what you said? Press the microphone and say it again.${SH.by ? ` (Heard by ${SH.by === 'the browser' ? SH.by : suName(SH.by)})` : ''}` : big ? `Press the microphone (or ${$('#ans') ? 'Space' : 'V'}) and say it in ${name}.` : '');
}
/* bars that move with the voice, the newest next to the microphone. While Whisper is writing, and with the browser's own
   recognition (it gives no sound levels), a calm wave shows that something is going on. */
function sayDraw() {
  const c = $('#saywave'); if (!c || !c.classList.contains('on')) return;
  const dpr = window.devicePixelRatio || 1, w = c.width = c.clientWidth * dpr, h = c.height = c.clientHeight * dpr, g = c.getContext('2d'), bar = 4 * dpr, step = 7 * dpr;
  const lv = SAY.state === 'rec' ? SH.live : null, big = !!c.closest('.sayrow'), from = big ? 56 * dpr : step / 2, n = Math.floor((w / 2 - from) / step);
  const top = lv ? lv.reduce((a, b) => Math.max(a, b), .05) : 1, still = matchMedia('(prefers-reduced-motion: reduce)').matches, t = still ? 0 : performance.now() / 260;
  g.fillStyle = getComputedStyle(c).color;
  for (let i = 0; i < n; i++) {
    let v = .16 + .12 * Math.sin(t - i * .55);
    if (lv) { const e = lv.length - i * 4; v = e > 0 ? Math.sqrt(Math.max(...lv.slice(Math.max(0, e - 4), e)) / top) : 0; }      /* 4 x 10 ms for one bar */
    const y = Math.max(bar, v * h * .96); g.globalAlpha = 1 - i / n * .75;
    for (const x of [w / 2 + from + i * step - bar / 2, w / 2 - from - i * step - bar / 2]) { g.beginPath(); g.roundRect(x, (h - y) / 2, bar, y, bar / 2); g.fill(); }
  }
  if (!lv && !still) { cancelAnimationFrame(SAY.raf); SAY.raf = requestAnimationFrame(sayDraw); }
}
async function say() {
  if (SAY.state === 'rec') return SH.off?.();
  if (SAY.state !== 'idle' || !$('#say') || SES.revealed) return;
  AU.stop(); const ses = SES, s = cur(), g = SH.gen, here = () => SES === ses && SH.gen === g && !SES.revealed && !!$('#say');
  sayState('ask', 'Opening the microphone…');
  const kind = await sayKind(); if (!here()) return;
  if (kind === 'none') { sayState('idle'); SAY.kind = null; return shHelp(); }
  let text = '', sound = null, problem = '';
  try {
    if (kind === 'whisper') {
      if (!P.say) { P.say = true; savePrefs(); }
      shWarm(sayLang()); await micOn(false); if (!here()) return micLater();
      if (!MIC.now) throw new Error('The microphone was disconnected.');
      SH.state = 'say'; sayState('rec', 'Speak now. It stops by itself when you are silent.');
      /* time to think: 15 s before the first word, 2.2 s between words */
      sound = await micTake({ends: true, voice: true, say: 8000, quiet: 2200, here: () => !!$('#say')});
      if (sound === undefined || !here()) return micLater();
      SH.state = 'idle'; micLater();
      if (sound) {
        const show = SAY.show; sayState('check', 'Writing down what you said…'); SAY.show = show;
        const slow = setTimeout(() => { if (here() && SAY.state === 'check') $('#saymsg').textContent = 'Still working. The first time it needs up to 30 seconds…'; }, 5000);
        try { text = (await shAsk(sound, sound.from, sound.to, sayLang() === LX.t ? s.norwegian : s.english, sayLang())).trim(); } finally { clearTimeout(slow); }
      }
    } else { text = await sayBrowser(here); SH.by = 'the browser'; }
  } catch (e) { problem = MIC_ERR[e.name] || e.message; }
  if (!here()) return;
  SH.state = 'idle'; const show = SAY.show;
  if (text) { SES.heard = text; SES.heardIn = sayLang(); SES.said = sound; const a = $('#ans'), h = $('#heard'); if (a) a.value = text; else h.textContent = text; }
  sayState('idle', text ? undefined : problem || 'Nothing was heard. Check that the right microphone is chosen, then try again.');
  $('#saymsg').classList.toggle('w-extra', !text);
  if (show) { if (problem) toast(problem, 'bad'); reveal(); }                 /* asked for the answer meanwhile: also when nothing was heard */
}
function sayBrowser(here) {
  return new Promise((done, fail) => {
    const rec = new (saySR())(); let text = '';
    rec.lang = LX.info(sayLang()).locale; rec.interimResults = true;
    rec.onresult = e => { text = [...e.results].map(r => r[0].transcript).join(' '); if (here()) $('#saymsg').textContent = text; };
    rec.onerror = e => { const m = {'not-allowed': MIC_ERR.NotAllowedError, network: 'Speaking an answer needs an internet connection in this browser.', 'audio-capture': MIC_ERR.NotFoundError}[e.error]; if (m) fail(new Error(m)); };
    const off = SH.off = (now, dropped) => { if (dropped) rec.abort(); else rec.stop(); };
    rec.onend = () => { if (SH.off === off) SH.off = null; done(text.trim()); };
    rec.start(); sayState('rec', 'Speak now.');
  });
}
/* what was said, under the answer: {html, same} */
function sayResult(s, mode) {
  const play = SES.said ? `<button class="btn sm ghost" data-act="say-play">${ic('play', 15)} Your voice</button>` : '';
  if (mode === 'listen' && SES.heardIn !== LX.t) { const same = sameMeaning(s, SES.heard); return {same, html: `<div class="typed">You said: ${esc(SES.heard)} ${play}${same ? '<div class="verdict">Exact match</div>' : ''}</div>`}; }
  const words = shDiff(SES.heard, s.norwegian), same = words.length > 0 && words.every(w => w.t === 'good');
  return {same, html: `<div class="typed saidbox"><div class="row" style="gap:8px">You said: ${play}</div>${shWordsHtml(words)}${same ? '<div class="verdict">All words right</div>' : ''}</div>`};
}
function sayPlay() {
  const x = SES?.said; if (!x) return; shQuiet();
  const c = shCtx(), n = SH.src = c.createBufferSource(); n.buffer = x.buf; n.connect(c.destination); n.onended = () => { if (SH.src === n) SH.src = null; }; n.start(0, x.from, x.to - x.from);
}

/* ---------- Shadowing of the sentence that was just answered; the answer waits behind it and is graded as usual ---------- */
const shInline = () => !!SES && SES.cmode !== 'shadow';
function shOpen() {
  if (!SES?.revealed || SES.done || SES.busy || $('#shadow')) return;
  AU.stop(); shQuiet(); const box = $('.pbody'); [...box.children].forEach(x => { x.hidden = true; }); box.classList.add('tight', 'shover');
  box.insertAdjacentHTML('beforeend', '<div id="shadow" class="shadow"></div>'); drawShadow(cur());
}
function shClose() {
  shStop(); AU.stop(); $('#shadow')?.remove(); const box = $('.pbody'); if (!box) return;
  box.classList.remove('tight', 'shover'); [...box.children].forEach(x => { x.hidden = false; });
}
Object.assign(ACT, {say, 'say-lang': sayPicked, 'say-help': () => { SAY.kind = null; return shHelp(); }, 'say-play': sayPlay, 'sh-open': shOpen, 'sh-close': shClose});
