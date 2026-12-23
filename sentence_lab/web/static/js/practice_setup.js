'use strict';
/* Practice view part 1: choose mode, filters and session options.
   Needs: shell.js */
let SES = null;
/* "Contains the word": belongs to one database and is forgotten when the app closes, so it never hides sentences by surprise */
const PW = {db: null, words: '', word_in: 'both', word_start: false};
const pwOn = () => { if (PW.db !== S.db) Object.assign(PW, {db: S.db, words: '', word_in: 'both'}); if (!LX.s) PW.word_in = 'both'; return !!PW.words.trim(); };
const pwCfg = () => pwOn() ? {words: PW.words, word_in: PW.word_in, word_start: PW.word_start} : {};
const pwList = () => PW.words.split(/[,;،؛、，\n]/).map(normTxt).filter(Boolean);
/* is this written word one of the searched ones? */
const pwHit = w => { const n = normTxt(w); return pwList().some(x => x.split(' ').some(y => PW.word_start ? n.startsWith(y) : n === y)); };
const pwMark = (text, on) => { if (!on) return esc(text); let out = '', at = 0; for (const m of String(text).matchAll(WRE)) if (m[0].split('\u200c').concat(m[0]).some(pwHit)) { out += esc(text.slice(at, m.index)) + `<mark>${esc(m[0])}</mark>`; at = m.index + m[0].length; } return out + esc(text.slice(at)); };
const serverCfg = (x = {}) => { const c = P.cfg; return {lmin: c.lmin, lmax: c.lmax, tags: c.tags, tag_mode: c.tag_mode, strategy: c.strategy, days: c.days, count: c.count, shuffle: c.shuffle, ...pwCfg(), ...x}; };
async function vPractice() { if (SES && SES.done) return renderSummary(); if (SES) return renderCard(); return renderSetup(); }
async function renderSetup() {
  const here = onPage('practice'), t = await api('tags'); if (!here() || SES) return; S.tags = t.tags;
  const c = P.cfg, needDays = ['wrong_since', 'correct_since', 'stale'].includes(c.strategy);
  const lvOpts = v => [...Array(10)].map((_, i) => `<option value="${i + 1}" ${+v === i + 1 ? 'selected' : ''}>${i + 1}</option>`).join('');
  const strat = STRATS.find(s => s[0] === c.strategy) || STRATS[0];
  const modes = `<div class="card"><h3>How do you want to practise?</h3><p class="hint" style="margin:-4px 0 10px">Tick one or more. With several ticked, each sentence uses one of them at random.</p><div class="modes">${Object.entries(MODES).filter(([k]) => modeOn(k)).map(([k, m]) => `<button class="mode ${modesNow().includes(k) ? 'on' : ''}" data-act="cfg-mode" data-v="${k}" aria-pressed="${modesNow().includes(k)}"><b>${ic(m.icon, 18)} ${m.name}<i class="tick">${ic('check', 13)}</i></b><small>${fill(m.sub)}</small></button>`).join('')}</div>
      <div class="row" style="gap:6px;margin-top:10px"><button class="chip" data-act="cfg-modes-all">Select all</button></div></div>`;
  const on = pwOn(), few = !ALLTAGS && S.tags.length > 14, shown = few ? S.tags.filter((t, i) => i < 12 || c.tags.includes(t.tag)) : S.tags;
  const word = `<div class="f"><label for="pword">Contains the word</label><input class="input" id="pword" data-inp="pword" dir="auto" autocomplete="off" spellcheck="false" placeholder="${LX.s ? `${tName()} or ${sName()}` : tName()}" value="${esc(PW.words)}">
      <div id="pwopt" ${on ? '' : 'hidden'}>${LX.s ? `<div class="seg" role="group" aria-label="Where to look">${[['both', 'Both'], ['t', tName()], ['s', sName()]].map(o => `<button class="${PW.word_in === o[0] ? 'on' : ''}" data-act="pw-in" data-v="${o[0]}" aria-pressed="${PW.word_in === o[0]}">${o[1]}</button>`).join('')}</div>` : ''}
        <label class="switch"><input type="checkbox" data-chg="pw-start" ${PW.word_start ? 'checked' : ''}> <span>Longer words too <span class="hint">(cat → cats)</span></span></label></div>
      <span class="hint">Several words: put a comma between them.</span></div>`;
  const which = `<div class="fgrid">
      ${word}
      <div class="row"><label class="f">Level from<select data-chg="cfg" data-k="lmin" data-num="1">${lvOpts(c.lmin)}</select></label><label class="f">to<select data-chg="cfg" data-k="lmax" data-num="1">${lvOpts(c.lmax)}</select></label></div>
      <div class="f"><span>Topics ${c.tags.length ? `<a href="#" data-act="cfg-cleartags">clear</a>` : '<span class="hint">(none selected means all)</span>'}</span>
        <div class="row" style="gap:6px">${S.tags.length ? shown.map(t => `<button class="chip ${c.tags.includes(t.tag) ? 'on' : ''}" data-act="cfg-tag" data-v="${esc(t.tag)}">${esc(t.tag)} <span class="n">${t.n}</span></button>`).join('') + (S.tags.length > 14 ? `<a href="#" class="moretags" data-act="cfg-alltags">${few ? `Show all ${S.tags.length}` : 'Show fewer'}</a>` : '') : '<span class="muted">No tags yet</span>'}</div>
        ${c.tags.length > 1 ? `<div class="seg" style="width:fit-content"><button class="${c.tag_mode === 'any' ? 'on' : ''}" data-act="cfg-tagmode" data-v="any">Any of these</button><button class="${c.tag_mode === 'all' ? 'on' : ''}" data-act="cfg-tagmode" data-v="all">All of these</button></div>` : ''}</div>
      <label class="f">Pick sentences by<select data-chg="cfg" data-k="strategy" style="width:100%">${STRATS.map(s => `<option value="${s[0]}" ${c.strategy === s[0] ? 'selected' : ''}>${s[1]}</option>`).join('')}</select><span class="hint">${strat[2]}</span></label>
      ${needDays ? `<label class="f">Number of days<input class="input" type="number" min="1" max="365" value="${c.days}" data-chg="cfg" data-k="days" data-num="1" style="max-width:140px"></label>` : ''}</div>`;
  const opts = `
      <label class="f">Number of sentences<select data-chg="cfg" data-k="count" data-num="1" style="width:100%">${[10, 20, 30, 50, 100, 0].map(n => `<option value="${n}" ${+c.count === n ? 'selected' : ''}>${n || 'All that match'}</option>`).join('')}</select></label>
      <label class="f">Audio speed<select data-chg="pref" data-k="rate" data-num="1" style="width:100%">${[[.6, 'Slow (0.6x)'], [.8, 'Relaxed (0.8x)'], [1, 'Normal'], [1.2, 'Fast (1.2x)']].concat([.6, .8, 1, 1.2].includes(+P.rate) ? [] : [[+P.rate || 1, `${P.rate}x`]]).sort((a, b) => a[0] - b[0]).map(r => `<option value="${r[0]}" ${+P.rate === r[0] ? 'selected' : ''}>${r[1]}</option>`).join('')}</select></label>
      <label class="switch"><input type="checkbox" data-chg="cfg" data-k="shuffle" ${c.shuffle ? 'checked' : ''}> Shuffle the order</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="autoplay" ${P.autoplay ? 'checked' : ''}> Play audio automatically</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="autoAnswer" ${P.autoAnswer ? 'checked' : ''}> Play the answer when revealed</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="typeAnswer" ${P.typeAnswer ? 'checked' : ''}> Show a box to type my answer</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="requeue" ${P.requeue ? 'checked' : ''}> Ask missed sentences again at the end</label>`;
  const start = `<div><p id="cnt" class="muted">Counting…</p><div class="row pfilters" id="pfilters"></div></div>
      <button class="btn primary lg" id="startbtn" data-act="start" disabled>${ic('play', 18)} Start session</button>`;
  putView(cols(fold('p-which', 'Which sentences', which) + fold('p-session', 'This session', `<div class="fgrid">${opts}</div>`), modes + `<div id="psample"></div><div class="startbar">${start}</div>`));
  updateCount();
}
let ALLTAGS = false, updateRun = 0;
/* which filters are on (a click removes one), and the first sentences with the word */
function drawPicked(r) {
  const c = P.cfg, f = [], add = (k, label) => f.push(`<button class="chip on" data-act="pf-clear" data-k="${k}" title="Remove this filter">${esc(label)} ${ic('x', 13)}</button>`);
  if (pwOn()) add('word', `“${PW.words.trim()}”${PW.word_in === 'both' ? '' : ' in ' + (PW.word_in === 't' ? tName() : sName())}`);
  if (c.lmin > 1 || c.lmax < 10) add('level', `Level ${c.lmin}–${c.lmax}`);
  if (c.tags.length) add('tags', c.tags.join(c.tag_mode === 'all' ? ' + ' : ' or '));
  if (c.strategy !== 'smart') add('strategy', (STRATS.find(s => s[0] === c.strategy) || STRATS[0])[1]);
  $('#pfilters').innerHTML = f.join('');
  const rows = pwOn() ? r.sample || [] : [];
  $('#psample').innerHTML = rows.length ? `<div class="card psample"><h3>Sentences with this word</h3><div class="feed">${rows.map(s => `<div class="it"><button class="icon-btn sm" data-play="${esc(s.norwegian)}" data-lang="${LX.t}" title="Play" aria-label="Play">${ic('volume', 16)}</button><div><div ${tAttr()}>${pwMark(s.norwegian, PW.word_in !== 's')}</div>${trOf(s) ? `<div class="muted" ${sAttr()}>${pwMark(s.english, PW.word_in !== 't')}</div>` : ''}</div></div>`).join('')}</div>${r.total > rows.length ? `<p class="hint">and ${r.total - rows.length} more</p>` : ''}</div>` : '';
}
const updateCount = debounce(async () => {
  const el = $('#cnt'); if (!el) return; const run = updateRun = (updateRun || 0) + 1;
  try { const r = await api('practice/queue', {method: 'POST', body: serverCfg({preview: true})}); if (run !== updateRun || !$('#cnt')) return; const n = P.cfg.count > 0 ? Math.min(P.cfg.count, r.total) : r.total;
    el.innerHTML = r.total ? `<b>${r.total}</b> sentences match. This session: <b>${n}</b>.` : 'No sentences match. Try other filters.'; const b = $('#startbtn'); if (b) b.disabled = !r.total; drawPicked(r); }
  catch (e) { el.textContent = e.message; }
}, 150);
function beginSession(rows, modes, word = false) {
  SES = {queue: rows.slice(), i: 0, results: [], startedAt: Date.now(), requeued: new Set(), revealed: false, done: false, modes: modes || modesNow(), busy: false, word};
  AU.prefetch(rows[0]?.norwegian, LX.t); AU.prefetch(rows[1]?.norwegian, LX.t); prefetchMarks(rows.map(r => r.norwegian)); go('practice');
}


Object.assign(ACT, {
  'cfg-mode': b => { const k = b.dataset.v, now = modesNow(), a = P.cfg.modes = [...P.cfg.modes.filter(m => !modeOn(m)), ...now], i = a.indexOf(k);   /* modes this database cannot use stay ticked for the others */
    if (i < 0) a.push(k); else if (now.length > 1) a.splice(i, 1); else return toast('Keep at least one mode selected.');
    a.sort((x, y) => MODE_KEYS.indexOf(x) - MODE_KEYS.indexOf(y)); savePrefs(); renderSetup(); },
  'cfg-modes-all': () => { P.cfg.modes = MODE_KEYS.slice(); savePrefs(); renderSetup(); },
  'cfg-tag': b => { const t = b.dataset.v, a = P.cfg.tags, i = a.indexOf(t); i < 0 ? a.push(t) : a.splice(i, 1); savePrefs(); renderSetup(); },
  'cfg-cleartags': () => { P.cfg.tags = []; savePrefs(); renderSetup(); },
  'cfg-alltags': () => { ALLTAGS = !ALLTAGS; renderSetup(); },
  'pw-in': b => { PW.word_in = b.dataset.v; $$('[data-act=pw-in]').forEach(x => { const on = x === b; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); }); updateCount(); },
  'pf-clear': b => { const k = b.dataset.k, c = P.cfg; if (k === 'word') PW.words = ''; else if (k === 'level') { c.lmin = 1; c.lmax = 10; } else if (k === 'tags') c.tags = []; else c.strategy = 'smart'; savePrefs(); renderSetup(); },
  'cfg-tagmode': b => { P.cfg.tag_mode = b.dataset.v; savePrefs(); renderSetup(); },
  start: async () => { const q = await api('practice/queue', {method: 'POST', body: serverCfg()}); if (!q.rows.length) return toast('No sentences match these settings.', 'bad'); beginSession(q.rows, null, pwOn() && PW.word_in !== 's'); }
});
INP.pword = el => { pwOn(); PW.words = el.value; $('#pwopt').hidden = !pwOn(); updateCount(); };
Object.assign(CHG, {
  'pw-start': el => { PW.word_start = el.checked; updateCount(); },
  cfg: el => { const k = el.dataset.k; P.cfg[k] = el.type === 'checkbox' ? el.checked : el.dataset.num ? numOf(el) : el.value;
    if (P.cfg.lmin > P.cfg.lmax) { if (k === 'lmin') P.cfg.lmax = P.cfg.lmin; else P.cfg.lmin = P.cfg.lmax; }
    savePrefs(); k === 'strategy' || k === 'lmin' || k === 'lmax' ? renderSetup() : updateCount(); }
});
