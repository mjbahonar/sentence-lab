'use strict';
/* Practice view part 2: the question card, answer check, grading and summary.
   Needs: practice_setup.js (SES, serverCfg) */
const normTxt = s => s.toLowerCase().normalize('NFC').replace(/[.,!?;:«»"“”'’()–—-]/g, ' ').replace(/\s+/g, ' ').trim();
function diffHtml(target, typed) {
  const a = normTxt(target).split(' ').filter(Boolean), b = normTxt(typed).split(' ').filter(Boolean), n = a.length, m = b.length;
  const dp = Array.from({length: n + 1}, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  let i = 0, j = 0; const out = [], miss = [];
  while (i < n && j < m) { if (a[i] === b[j]) { out.push(`<span class="w-ok">${esc(b[j])}</span>`); i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) miss.push(a[i++]); else out.push(`<span class="w-extra">${esc(b[j++])}</span>`); }
  while (i < n) miss.push(a[i++]); while (j < m) out.push(`<span class="w-extra">${esc(b[j++])}</span>`);
  return {same: a.join(' ') === b.join(' '), html: out.join(' '), missing: miss};
}
const cur = () => SES.queue[SES.i];
function renderCard() {
  const s = cur(), ms = SES.modes.filter(k => s.english || k !== 'translate');
  /* the mode is drawn once per card, so leaving the page and coming back shows the same question */
  const mode = SES.modeAt === SES.i && SES.cmode ? SES.cmode : ms.length ? ms[Math.floor(Math.random() * ms.length)] : 'dictation';
  Object.assign(SES, {cmode: mode, modeAt: SES.i, revealed: false, t0: Date.now(), typed: '', hint: false});
  const total = SES.queue.length, done = SES.results.length, ok = SES.results.filter(r => r.ok).length;
  const play = (t, l, label) => `<button class="btn" data-play="${esc(t)}" data-lang="${l}">${ic('volume', 16)} ${label}</button>`;
  const prompt = {
    listen: `<span class="q-label">Listen. What does it mean?</span><button class="bigplay" id="bigplay" data-play="${esc(s.norwegian)}" data-lang="no" aria-label="Play sentence">${ic('volume', 44)}</button>`,
    dictation: `<span class="q-label">Listen and type what you hear</span><button class="bigplay" id="bigplay" data-play="${esc(s.norwegian)}" data-lang="no" aria-label="Play sentence">${ic('volume', 44)}</button>`,
    translate: `<span class="q-label">Say this in Norwegian</span><div class="q-text">${esc(s.english)}</div>${play(s.english, 'en', 'Hear English')}`,
    read: `<span class="q-label">What does this mean?</span><div class="q-text no">${esc(s.norwegian)}</div>${play(s.norwegian, 'no', 'Hear Norwegian')}`
  }[mode];
  const wantInput = P.typeAnswer && mode !== 'read', SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  $('#view').innerHTML = `<div class="card pcard"><div class="pbar"><span class="chip">${MODES[mode].name}</span><div class="bar"><i style="width:${SES.i / total * 100}%"></i></div><b>${SES.i + 1} / ${total}</b><button class="icon-btn" data-act="quit" title="End session" aria-label="End session">${ic('x')}</button></div>
    <div class="pbody">${prompt}<div id="zone" style="display:grid;gap:14px;justify-items:center;width:100%">
      ${wantInput ? `<div class="ansrow"><input class="input lg" id="ans" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="${mode === 'listen' ? 'Type the English meaning (optional)' : 'Type the Norwegian sentence'}">${SR ? `<button class="icon-btn" data-act="mic" title="Speak your answer" aria-label="Speak your answer">${ic('mic')}</button>` : ''}</div>` : ''}
      <div id="hint"></div>
      <div class="acts">${mode !== 'read' ? `<button class="btn ghost" data-act="hint">${ic('bulb', 16)} Hint</button>` : ''}<button class="btn ghost" data-act="skip">${ic('skip', 16)} Skip</button><button class="btn primary lg" data-act="reveal">Show answer <kbd>Space</kbd></button></div></div></div>
    <div class="pfoot"><span class="row" style="gap:6px">${lvPill(s.level)}${s.tags.map(t => `<span class="chip">${esc(t)}</span>`).join('')}</span>
      <span class="row" style="gap:6px">${done ? `${ok} of ${done} right` : 'No answers yet'}<button class="icon-btn sm ${s.starred ? 'on' : ''}" data-act="star-cur" title="Star this sentence">${ic('star', 16)}</button></span></div></div>`;
  if (P.autoplay && (mode === 'listen' || mode === 'dictation' || mode === 'read')) AU.play(s.norwegian, 'no', $('#bigplay'));
  $('#ans')?.focus(); AU.prefetch(SES.queue[SES.i + 1]?.norwegian, 'no'); AU.prefetch(SES.queue[SES.i + 2]?.norwegian, 'no');
}
function reveal() {
  if (!SES || SES.revealed || SES.done) return;
  const s = cur(), mode = SES.cmode; SES.revealed = true; SES.ms = Date.now() - SES.t0; SES.typed = ($('#ans')?.value || '').trim();
  let same = false, typedHtml = '';
  if (SES.typed) {
    if (mode === 'translate' || mode === 'dictation') { const d = diffHtml(s.norwegian, SES.typed); same = d.same;
      typedHtml = `<div class="typed">You wrote: ${d.html}${d.missing.length ? `<div>Missing: ${d.missing.map(w => `<span class="w-miss">${esc(w)}</span>`).join(' ')}</div>` : ''}${same ? '<div class="verdict">Exact match</div>' : ''}</div>`; }
    else typedHtml = `<div class="typed">You wrote: ${esc(SES.typed)}</div>`;
  }
  $('#zone').innerHTML = `<div class="answer">
      <div class="arow"><span class="tag">NO</span><span class="t">${nwords(s.norwegian)}</span><button class="icon-btn" data-play="${esc(s.norwegian)}" data-lang="no" title="Play Norwegian" aria-label="Play Norwegian">${ic('volume')}</button></div>
      ${s.english ? `<div class="arow"><span class="tag">EN</span><span class="t en">${esc(s.english)}</span><button class="icon-btn" data-play="${esc(s.english)}" data-lang="en" title="Play English" aria-label="Play English">${ic('volume')}</button></div>` : ''}
      ${s.notes ? `<div class="muted">${esc(s.notes)}</div>` : ''}${typedHtml}</div>
    <div class="grade"><button class="btn bad lg" data-act="grade" data-v="0">${ic('x', 18)} Not yet <kbd>2</kbd></button><button class="btn ok lg ${same ? 'suggest' : ''}" data-act="grade" data-v="1">${ic('check', 18)} Got it <kbd>1</kbd></button></div>
    <span class="muted kbd-tip">Tip: click a word to look it up. <kbd>R</kbd> replays the Norwegian, <kbd>E</kbd> plays English</span>`;
  markWords($('#zone'));
  if (P.autoAnswer) AU.play(mode === 'listen' && s.english ? s.english : s.norwegian, mode === 'listen' && s.english ? 'en' : 'no');
}
async function grade(ok) {
  if (!SES || !SES.revealed || SES.busy) return; SES.busy = true; const s = cur();
  try {
    await api('attempt', {method: 'POST', body: {id: s.id, correct: ok, mode: SES.cmode, ms: SES.ms, answer: SES.typed}});
    SES.results.push({s, ok, ms: SES.ms});
    if (!ok && P.requeue && !SES.requeued.has(s.id)) { SES.requeued.add(s.id); SES.queue.push(s); }
    AU.stop(); SES.i++;
    if (SES.i >= SES.queue.length) { SES.done = true; renderSummary(); } else renderCard();
  } catch (e) { toast(e.message, 'bad'); } finally { SES.busy = false; }
}
function renderSummary() {
  const r = SES.results, ok = r.filter(x => x.ok).length, mins = Math.max(1, Math.round((Date.now() - SES.startedAt) / 60000));
  const last = new Map(); r.forEach(x => last.set(x.s.id, x)); const missed = [...last.values()].filter(x => !x.ok).map(x => x.s);
  $('#view').innerHTML = `<div class="summary"><div class="card" style="text-align:center;display:grid;gap:8px;justify-items:center"><h3 style="margin:0">Session finished</h3>
    <div class="bigpct" style="color:${pct(ok, r.length) >= 70 ? 'var(--birch)' : 'var(--amber)'}">${pct(ok, r.length)}%</div>
    <p class="muted">${ok} of ${r.length} answers right in about ${mins} min</p>
    <div class="row" style="justify-content:center"><button class="btn primary" data-act="newsession">${ic('rotate', 16)} New session</button>${missed.length ? `<button class="btn" data-act="redomissed">Practise ${missed.length} missed again</button>` : ''}<button class="btn ghost" data-act="godash">Dashboard</button></div></div>
    ${missed.length ? `<div class="card"><h3>Still to learn</h3><div class="feed">${missed.map(s => `<div class="it"><button class="icon-btn sm" data-play="${esc(s.norwegian)}" data-lang="no">${ic('volume', 16)}</button><div style="flex:1"><b>${nwords(s.norwegian)}</b><div class="muted">${esc(s.english)}</div></div></div>`).join('')}</div></div>` : '<div class="card empty"><h3>Perfect round</h3><p class="muted">Every sentence was right.</p></div>'}</div>`;
  markWords($('#view'));
}


Object.assign(ACT, {
  reveal,
  hint: () => { const s = cur(), w = s.norwegian.replace(/[.,!?;:]/g, '').split(/\s+/); SES.hint = !SES.hint;
    $('#hint').innerHTML = SES.hint ? `<div class="hintline">${SES.cmode === 'listen' ? w.length + ' words' : w.map(x => x[0] + '·'.repeat(Math.max(0, x.length - 1))).join('  ')}</div>` : ''; },
  skip: () => { AU.stop(); SES.i++; if (SES.i >= SES.queue.length) { SES.done = true; renderSummary(); } else renderCard(); },
  grade: b => grade(b.dataset.v === '1'),
  quit: async () => { if (SES.results.length && !await confirmBox('End session', 'Your answers so far are already saved.', 'End session')) return; if (SES.results.length) { SES.done = true; renderSummary(); } else { SES = null; renderSetup(); } },
  newsession: () => { SES = null; renderSetup(); },
  redomissed: () => { const last = new Map(); SES.results.forEach(x => last.set(x.s.id, x)); const rows = [...last.values()].filter(x => !x.ok).map(x => x.s); beginSession(rows, SES.modes); },
  'star-cur': async b => { const s = cur(); s.starred = s.starred ? 0 : 1; await api('sentences/' + s.id, {method: 'PUT', body: {starred: !!s.starred}}); b.classList.toggle('on', !!s.starred); },
  mic: b => { const SR = window.SpeechRecognition || window.webkitSpeechRecognition; if (!SR) return; const rec = new SR(); rec.lang = SES.cmode === 'listen' ? 'en-GB' : 'nb-NO'; rec.interimResults = true;
    b.classList.add('playing'); rec.onresult = e => { const a = $('#ans'); if (a) a.value = [...e.results].map(r => r[0].transcript).join(' '); }; rec.onend = rec.onerror = () => b.classList.remove('playing'); rec.start(); }
});

/* keyboard shortcuts while practising */
document.addEventListener('keydown', e => {
  if (!SES || S.view !== 'practice' || SES.done || $('.overlay')) return;
  const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName);
  if (typing) { if (e.key === 'Enter' && !SES.revealed) { e.preventDefault(); reveal(); } return; }
  const k = e.key.toLowerCase(), s = cur();
  if (k === ' ' || k === 'enter') { e.preventDefault(); if (!SES.revealed) reveal(); else AU.play(s.norwegian, 'no'); }
  else if (SES.revealed && (k === '1' || k === 'arrowright')) grade(true);
  else if (SES.revealed && (k === '2' || k === 'arrowleft')) grade(false);
  else if (k === 'r') AU.play(s.norwegian, 'no'); else if (k === 'e' && s.english) AU.play(s.english, 'en');
  else if (k === 's') $('[data-act=star-cur]')?.click(); else if (k === 'h' && !SES.revealed) ACT.hint();
});
