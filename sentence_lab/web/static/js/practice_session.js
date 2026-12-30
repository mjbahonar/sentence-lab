'use strict';
/* Practice view part 2: the question card, answer check, grading and summary.
   Needs: practice_setup.js (SES, serverCfg) */
function diffHtml(target, typed) {
  const a = pieces(target), b = pieces(typed), n = a.length, m = b.length;
  const dp = Array.from({length: n + 1}, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  let i = 0, j = 0; const out = [], miss = [];
  while (i < n && j < m) { if (a[i] === b[j]) { out.push(`<span class="w-ok">${esc(b[j])}</span>`); i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) miss.push(a[i++]); else out.push(`<span class="w-extra">${esc(b[j++])}</span>`); }
  while (i < n) miss.push(a[i++]); while (j < m) out.push(`<span class="w-extra">${esc(b[j++])}</span>`);
  return {same: a.join(' ') === b.join(' '), html: out.join(pieceGap()), missing: miss};
}
const cur = () => SES.queue[SES.i];
/* Listen: the answer is the sentence itself, or the translation word for word or one of its choices ("dinner / supper"). Other wordings may be right too, so nothing is called wrong. */
const sameMeaning = (s, t) => !!normTxt(t) && [s.norwegian, trOf(s) || '', ...(trOf(s) || '').split(/\s*[/;]\s*/)].some(x => normTxt(x) === normTxt(t));
/* the words of a sentence, for Fill the gap and Word order */
const pwords = t => [...String(t || '').matchAll(WRE)].map(m => ({w: m[0], i: m.index}));
/* Word order also needs the numbers: "Toget går 9.30" has three tiles */
const ORE = /\p{N}+(?:[.,:]\p{N}+)+|[\p{L}\p{N}][\p{L}\p{M}\p{N}]*(?:[-'’\u200c][\p{L}\p{N}][\p{L}\p{M}\p{N}]*)*/gu;
const owords = t => [...String(t || '').matchAll(ORE)].map(m => m[0]);
const modeFits = (k, s) => { const n = (k === 'order' ? owords : pwords)(s.norwegian).length;
  return modeOn(k) && (trOf(s) || k !== 'translate') && (k !== 'cloze' || n >= 2) && (k !== 'order' || (n >= 3 && n <= 16)); };
/* which word to hide: the one the session was made for, one of My words "to learn" if there is one, else a longer word that is not a name */
function clozePick(s) {
  const ws = pwords(s.norwegian), asked = SES.word ? ws.filter(x => pwHit(x.w)) : [], learn = asked.length ? asked : ws.filter(x => W.marks.get(wnorm(x.w)) === 'learning');
  const plain = ws.filter((x, j) => x.w.length >= 3 && !(j > 0 && /^\p{Lu}/u.test(x.w)));
  const pool = learn.length ? learn : plain.length ? plain : ws;
  const top = pool.slice().sort((a, b) => b.w.length - a.w.length).slice(0, Math.max(1, Math.ceil(pool.length / 2)));
  return top[Math.floor(Math.random() * top.length)];
}
/* the first word without its capital, so it does not give the order away (German nouns and English I keep theirs) */
const midWord = w => /^\p{Lu}{2}/u.test(w) || LX.t === 'de' || (LX.t === 'en' && /^I(?!\p{L})/u.test(w)) ? w : lower(w[0]) + w.slice(1);
function orderTiles(s) {
  const ws = owords(s.norwegian).map((w, j) => ({t: j === 0 ? midWord(w) : w, id: j}));
  let mix = ws.slice();
  for (let n = 0; n < 8; n++) { mix = ws.slice().sort(() => Math.random() - .5); if (mix.some((x, j) => x.t !== ws[j].t)) break; }
  return {bank: mix, line: [], end: (s.norwegian.trim().match(/[.!?…؟。！？।]+$/) || [''])[0]};
}
function drawOrder() {
  SES.hint = false; $('#hint').innerHTML = '';                              /* it was about the word before */
  const o = SES.order, chip = (x, act) => `<button class="otile" data-act="${act}" data-id="${x.id}" ${tAttr()}>${esc(x.t)}</button>`;
  $('#oline').innerHTML = (o.line.map(x => chip(x, 'ord-del')).join('') || '<span class="muted">Tap the words in the right order</span>') + (o.line.length && !o.bank.length ? `<span class="oend">${esc(o.end)}</span>` : '');
  $('#obank').innerHTML = o.bank.map(x => chip(x, 'ord-add')).join('');
}
function renderCard() {
  if (S.view !== 'practice') return;                                        /* left while the answer was being saved: drawn on return */
  $('#cheer')?.remove();
  const s = cur(), ms = SES.modes.filter(k => modeFits(k, s));
  /* the mode is drawn once per card, so leaving the page and coming back shows the same question */
  const mode = SES.modeAt === SES.i && SES.cmode ? SES.cmode : ms.length ? ms[Math.floor(Math.random() * ms.length)] : 'dictation';
  const same = SES.modeAt === SES.i;
  Object.assign(SES, {cmode: mode, modeAt: SES.i, revealed: false, t0: Date.now(), typed: '', hint: false, heard: '', heardIn: '', said: null});
  if (mode === 'cloze' && !(same && SES.gap)) SES.gap = clozePick(s);
  if (mode === 'order' && !(same && SES.order)) SES.order = orderTiles(s);
  if (!same) { if (mode !== 'cloze') SES.gap = null; if (mode !== 'order') SES.order = null; }
  const g = SES.gap;
  const total = SES.queue.length, done = SES.results.length, ok = SES.results.filter(r => r.ok).length;
  const play = (t, l, label) => `<button class="btn" data-play="${esc(t)}" data-lang="${l}">${ic('volume', 16)} ${label}</button>`;
  const prompt = {
    listen: `<span class="q-label">Listen. What does it mean?</span><button class="bigplay" id="bigplay" data-play="${esc(s.norwegian)}" data-lang="${LX.t}" aria-label="Play sentence">${ic('volume', 44)}</button>`,
    dictation: `<span class="q-label">Listen and type what you hear</span><button class="bigplay" id="bigplay" data-play="${esc(s.norwegian)}" data-lang="${LX.t}" aria-label="Play sentence">${ic('volume', 44)}</button>`,
    translate: `<span class="q-label">Say this in ${tName()}</span><div class="q-text" ${sAttr()}>${esc(s.english)}</div>${play(s.english, LX.s, 'Hear ' + sName())}`,
    read: `<span class="q-label">What does this mean?</span><div class="q-text no" ${tAttr()}>${esc(s.norwegian)}</div>${play(s.norwegian, LX.t, 'Hear ' + tName())}`,
    cloze: g ? `<span class="q-label">Fill the gap</span><div class="q-text no cloze" ${tAttr()}>${esc(s.norwegian.slice(0, g.i))}<input class="gap" id="gap" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="Missing word" style="width:${Math.max(3, g.w.length) + 1.5}ch">${esc(s.norwegian.slice(g.i + g.w.length))}</div>${trOf(s) ? `<div class="q-en" ${sAttr()}>${esc(trOf(s))}</div>` : ''}` : '',
    order: `<span class="q-label">Put the words in the right order</span>${trOf(s) ? `<div class="q-en big" ${sAttr()}>${esc(trOf(s))}</div>` : ''}<div class="oline" id="oline" dir="${tDir()}"></div><div class="obank" id="obank" dir="${tDir()}"></div>`,
    shadow: '<div id="shadow" class="shadow"></div>'
  }[mode];
  const wantInput = P.typeAnswer && !['read', 'cloze', 'order', 'shadow'].includes(mode), big = mode === 'translate' && sayCan(), small = !big && wantInput && sayCan();
  $('#view').innerHTML = `<div class="card pcard"><div class="pbar"><span class="chip">${MODES[mode].name}</span><div class="bar"><i style="width:${SES.i / total * 100}%"></i></div><b>${SES.i + 1} / ${total}</b><button class="icon-btn" data-act="quit" title="End session" aria-label="End session">${ic('x')}</button></div>
    <div class="pbody ${mode === 'shadow' ? 'tight' : ''}">${prompt}<div id="zone" style="display:${mode === 'shadow' ? 'none' : 'grid'};gap:14px;justify-items:center;width:100%">
      ${big ? '<div class="sayrow"><canvas id="saywave" aria-hidden="true"></canvas><button class="shrec" id="say" data-act="say"></button></div>' : ''}
      ${wantInput ? `<div class="ansrow"><input class="input lg" id="ans" dir="auto" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="${mode === 'listen' ? LX.s ? `${sName()} meaning or ${tName()} sentence` : 'Type the meaning (optional)' : `Type the ${tName()} sentence`}">${small ? '<canvas id="saywave" aria-hidden="true"></canvas><button class="icon-btn" id="say" data-act="say"></button>' : ''}</div>` : big ? `<div class="heard" id="heard" ${tAttr()}></div>` : ''}
      ${small && mode === 'listen' ? sayPick() : ''}
      ${big || small ? '<p class="muted saymsg"><span id="saymsg" role="status"></span> <button class="linkbtn" id="sayhelp" data-act="say-help" hidden>Better recognition</button></p>' : ''}
      <div id="hint"></div>
      <div class="acts">${mode !== 'read' ? `<button class="btn ghost" data-act="hint">${ic('bulb', 16)} Hint</button>` : ''}<button class="btn ghost" data-act="skip">${ic('skip', 16)} Skip</button><button class="btn primary lg" data-act="reveal">Show answer <kbd>${wantInput || mode === 'cloze' ? 'Enter' : 'Space'}</kbd></button></div></div></div>
    <div class="pfoot"><span class="row" style="gap:6px">${lvPill(s.level)}${s.tags.map(t => `<span class="chip">${esc(t)}</span>`).join('')}</span>
      <span class="row" style="gap:6px">${done ? `${ok} of ${done} right` : 'No answers yet'}<button class="icon-btn sm ${s.starred ? 'on' : ''}" data-act="star-cur" title="Star this sentence">${ic('star', 16)}</button></span></div></div>`;
  if (P.autoplay && (mode === 'listen' || mode === 'dictation' || mode === 'read')) AU.play(s.norwegian, LX.t, $('#bigplay'));
  if (mode === 'order') drawOrder();
  if ($('#say')) sayReady(); else SAY.state = 'idle';
  if (mode === 'shadow') { SES.revealed = true; drawShadow(s); }
  ($('#ans') || $('#gap'))?.focus(); AU.prefetch(SES.queue[SES.i + 1]?.norwegian, LX.t); AU.prefetch(SES.queue[SES.i + 2]?.norwegian, LX.t);
}
function reveal() {
  if (!SES || SES.revealed || SES.done) return;
  if ((SAY.state === 'rec' || SAY.state === 'check') && !SAY.show) { SAY.show = true; return void SH.off?.(); }     /* first write down what is being said; pressed twice: do not wait */
  if (SAY.state !== 'idle') { shStop(); SAY.state = 'idle'; } SAY.show = false;
  const s = cur(), mode = SES.cmode; SES.revealed = true; SES.ms = Date.now() - SES.t0; SES.typed = ($('#ans')?.value ?? SES.heard ?? '').trim();
  let same = false, typedHtml = '';
  if (mode === 'cloze' && SES.gap) {
    const t = ($('#gap')?.value || '').trim(), w = SES.gap.w; SES.typed = t; same = !!t && normTxt(t) === normTxt(w);
    const gi = $('#gap'); if (gi) { gi.readOnly = true; gi.blur(); gi.classList.add(same ? 'ok' : 'bad'); }
    typedHtml = `<div class="typed">${t ? `You wrote: <span class="${same ? 'w-ok' : 'w-extra'}">${esc(t)}</span>` : 'No answer.'}${same ? '<div class="verdict">Right!</div>' : ` The missing word is <b class="w-ok">${esc(w)}</b>.`}</div>`;
  } else if (mode === 'order' && SES.order) {
    const built = SES.order.line.map(x => x.t).join(' '); SES.typed = built;
    $('#obank') && ($('#obank').innerHTML = '');
    if (built) { const d = diffHtml(s.norwegian, built); same = d.same && !SES.order.bank.length;
      typedHtml = `<div class="typed">You built: ${d.html}${d.missing.length ? `<div>Missing: ${d.missing.map(w => `<span class="w-miss">${esc(w)}</span>`).join(' ')}</div>` : ''}${same ? '<div class="verdict">Right order!</div>' : ''}</div>`; }
    else typedHtml = '<div class="typed">No words placed.</div>';
    $('#oline')?.classList.add(same ? 'ok' : 'bad');
  } else if (SES.typed && SES.typed === SES.heard) { ({html: typedHtml, same} = sayResult(s, mode));
  } else if (SES.typed) {
    if (mode === 'translate' || mode === 'dictation') { const d = diffHtml(s.norwegian, SES.typed); same = d.same;
      typedHtml = `<div class="typed">You wrote: ${d.html}${d.missing.length ? `<div>Missing: ${d.missing.map(w => `<span class="w-miss">${esc(w)}</span>`).join(' ')}</div>` : ''}${same ? '<div class="verdict">Exact match</div>' : ''}</div>`; }
    else { same = sameMeaning(s, SES.typed); typedHtml = `<div class="typed">You wrote: ${esc(SES.typed)}${same ? '<div class="verdict">Exact match</div>' : ''}</div>`; }
  }
  $('#zone').innerHTML = `<div class="answer">
      <div class="arow"><span class="tag">${tag(LX.t)}</span><span class="t" ${tAttr()}>${nwords(s.norwegian)}</span><button class="icon-btn" data-play="${esc(s.norwegian)}" data-lang="${LX.t}" title="Play ${tName()}" aria-label="Play ${tName()}">${ic('volume')}</button></div>
      ${trOf(s) ? `<div class="arow"><span class="tag">${tag(LX.s)}</span><span class="t en" ${sAttr()}>${esc(s.english)}</span><button class="icon-btn" data-play="${esc(s.english)}" data-lang="${LX.s}" title="Play ${sName()}" aria-label="Play ${sName()}">${ic('volume')}</button></div>` : ''}
      ${s.notes ? `<div class="muted" dir="auto">${esc(s.notes)}</div>` : ''}${typedHtml}</div>
    <button class="btn" data-act="sh-open" title="Repeat this sentence after the speaker and compare (P)">${ic('wave', 16)} Shadow this sentence <kbd>P</kbd></button>
    <div class="grade"><button class="btn bad lg" data-act="grade" data-v="0">${ic('x', 18)} Not yet <kbd>2</kbd></button><button class="btn ok lg ${same ? 'suggest' : ''}" data-act="grade" data-v="1">${ic('check', 18)} Got it <kbd>1</kbd></button></div>
    <span class="muted kbd-tip">Tip: ${dictOn() ? 'click a word to look it up. ' : ''}<kbd>R</kbd> replays the ${tName()}${LX.s ? `, <kbd>E</kbd> plays ${sName()}` : ''}</span>`;
  markWords($('#zone'));
  if (same) cheer($('#zone .answer'));
  if (P.autoAnswer) { const tr = mode === 'listen' && trOf(s); AU.play(tr || s.norwegian, tr ? LX.s : LX.t); }
}
async function grade(ok) {
  if (!SES || !SES.revealed || SES.busy) return; const ses = SES, s = cur(); ses.busy = true;
  if (SES.cmode === 'shadow') { SES.ms = Date.now() - SES.t0; } shStop();
  try {
    await api('attempt', {method: 'POST', body: {id: s.id, correct: ok, mode: SES.cmode, ms: SES.ms, answer: SES.typed}});
    if (SES !== ses) return;                                                /* another session or database meanwhile */
    SES.results.push({s, ok, ms: SES.ms});
    if (!ok && P.requeue && !SES.requeued.has(s.id)) { SES.requeued.add(s.id); SES.queue.push(s); }
    AU.stop(); SES.i++;
    if (SES.i >= SES.queue.length) { SES.done = true; renderSummary(); } else renderCard();
  } catch (e) { toast(e.message, 'bad'); } finally { ses.busy = false; }
}
function renderSummary() {
  micOff(); if (S.view !== 'practice') return;
  const r = SES.results, ok = r.filter(x => x.ok).length, mins = Math.max(1, Math.round((Date.now() - SES.startedAt) / 60000));
  const last = new Map(); r.forEach(x => last.set(x.s.id, x)); const missed = [...last.values()].filter(x => !x.ok).map(x => x.s);
  $('#view').innerHTML = `<div class="summary"><div class="card" style="text-align:center;display:grid;gap:8px;justify-items:center"><h3 style="margin:0">Session finished</h3>
    ${r.length ? `<div class="bigpct" style="color:${pct(ok, r.length) >= 70 ? 'var(--birch)' : 'var(--amber)'}">${pct(ok, r.length)}%</div>
    <p class="muted">${ok} of ${r.length} answers right in about ${mins} min</p>` : '<p class="muted">You did not mark any sentence as right or wrong, so your progress is unchanged.</p>'}
    <div class="row" style="justify-content:center"><button class="btn primary" data-act="newsession">${ic('rotate', 16)} New session</button>${missed.length ? `<button class="btn" data-act="redomissed">Practise ${missed.length} missed again</button>` : ''}<button class="btn ghost" data-act="godash">Dashboard</button></div></div>
    ${missed.length ? `<div class="card"><h3>Still to learn</h3><div class="feed">${missed.map(s => `<div class="it"><button class="icon-btn sm" data-play="${esc(s.norwegian)}" data-lang="${LX.t}" title="Play" aria-label="Play">${ic('volume', 16)}</button><div style="flex:1"><b ${tAttr()}>${nwords(s.norwegian)}</b><div class="muted" ${sAttr()}>${esc(trOf(s))}</div></div></div>`).join('')}</div></div>` : !r.length ? '' : '<div class="card empty"><h3>Perfect round</h3><p class="muted">Every sentence was right.</p></div>'}</div>`;
  markWords($('#view'));
}


Object.assign(ACT, {
  reveal,
  hint: () => { const s = cur(), w = LX.info(LX.t).spaces ? s.norwegian.replace(/[.,!?;:،؛؟¿¡]/g, '').split(/\s+/).filter(Boolean) : [s.norwegian.replace(/[\p{P}\s]/gu, '')]; SES.hint = !SES.hint;
    const dots = x => { const c = [...x]; return c[0] + '·'.repeat(Math.max(0, c.length - 1)); };
    if (SES.cmode === 'order') { const o = SES.order, next = owords(s.norwegian)[o.line.length]; if (!SES.hint || !next) return $('#hint').innerHTML = '';
      return $('#hint').innerHTML = `<div class="hintline">Next word: ${esc(o.line.length ? next : midWord(next))}</div>`; }
    $('#hint').innerHTML = SES.hint ? `<div class="hintline" dir="auto">${SES.cmode === 'listen' ? (LX.info(LX.t).spaces ? w.length + ' words' : [...w[0]].length + ' characters') : SES.cmode === 'cloze' ? dots(SES.gap.w) + ` (${SES.gap.w.length} letters)` : w.map(dots).join('  ')}</div>` : ''; },
  'ord-add': b => { const o = SES.order, j = o.bank.findIndex(x => x.id == b.dataset.id); if (j < 0 || SES.revealed) return; o.line.push(o.bank.splice(j, 1)[0]); drawOrder(); },
  'ord-del': b => { const o = SES.order, j = o.line.findIndex(x => x.id == b.dataset.id); if (j < 0 || SES.revealed) return; o.bank.push(o.line.splice(j, 1)[0]); drawOrder(); },
  skip: () => { AU.stop(); shStop(); SES.i++; if (SES.i >= SES.queue.length) { SES.done = true; renderSummary(); } else renderCard(); },
  grade: b => grade(b.dataset.v === '1'),
  quit: async () => { shStop(); if (SES.results.length && !await confirmBox('End session', 'Your answers so far are already saved.', 'End session')) return; if (SES.results.length) { SES.done = true; renderSummary(); } else { SES = null; micOff(); renderSetup(); } },
  newsession: () => { SES = null; renderSetup(); },
  redomissed: () => { const last = new Map(); SES.results.forEach(x => last.set(x.s.id, x)); const rows = [...last.values()].filter(x => !x.ok).map(x => x.s); beginSession(rows, SES.modes, SES.word); },
  'star-cur': async b => { const s = cur(); s.starred = s.starred ? 0 : 1; await api('sentences/' + s.id, {method: 'PUT', body: {starred: !!s.starred}}); b.classList.toggle('on', !!s.starred); }
});

let tabbed = false;                      /* moving with Tab, not with the mouse */
document.addEventListener('pointerdown', () => { tabbed = false; }, true);
document.addEventListener('keydown', e => { if (e.key === 'Tab') tabbed = true; }, true);
/* keyboard shortcuts while practising */
document.addEventListener('keydown', e => {
  if (!SES || S.view !== 'practice' || SES.done || $('.overlay')) return;
  if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return;          /* Alt+Left, Ctrl+R ... belong to the browser */
  if ((e.key === ' ' || e.key === 'Enter') && tabbed && document.activeElement.matches('button,a,summary')) return;   /* chosen with Tab: press that button */
  const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName);
  if (!typing && SES.cmode === 'order' && !SES.revealed && e.key === 'Backspace' && SES.order.line.length) { e.preventDefault(); SES.order.bank.push(SES.order.line.pop()); return drawOrder(); }
  if (e.key === ' ' && document.activeElement.id === 'ans' && !$('#ans').value && $('#say')) { e.preventDefault(); if (!e.repeat) say(); return; }      /* an answer never begins with a space */
  if (typing) { if (e.key === 'Enter' && !SES.revealed) { e.preventDefault(); reveal(); } return; }
  const k = e.key.toLowerCase(), s = cur();
  if ($('#shadow') && k === 'escape' && shInline()) return shClose();
  if ($('#shadow') && shKey(k)) return e.preventDefault();
  if (k === ' ' || k === 'enter') { e.preventDefault(); if (!SES.revealed) reveal(); else AU.play(s.norwegian, LX.t); }
  else if (SES.revealed && (k === '1' || k === 'arrowright')) grade(true);
  else if (SES.revealed && (k === '2' || k === 'arrowleft')) grade(false);
  else if (k === 'r') AU.play(s.norwegian, LX.t); else if (k === 'e' && trOf(s)) AU.play(s.english, LX.s);
  else if (k === 's') $('[data-act=star-cur]')?.click(); else if (k === 'h' && !SES.revealed) ACT.hint();
  else if (k === 'v' && !SES.revealed) say(); else if (k === 'p') shOpen();
});
