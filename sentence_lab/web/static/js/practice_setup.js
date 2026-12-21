'use strict';
/* Practice view part 1: choose mode, filters and session options.
   Needs: shell.js */
let SES = null;
const serverCfg = (x = {}) => { const c = P.cfg; return {lmin: c.lmin, lmax: c.lmax, tags: c.tags, tag_mode: c.tag_mode, strategy: c.strategy, days: c.days, count: c.count, shuffle: c.shuffle, ...x}; };
async function vPractice() { if (SES && SES.done) return renderSummary(); if (SES) return renderCard(); return renderSetup(); }
async function renderSetup() {
  S.tags = (await api('tags')).tags;
  const c = P.cfg, needDays = ['wrong_since', 'correct_since', 'stale'].includes(c.strategy);
  const lvOpts = v => [...Array(10)].map((_, i) => `<option value="${i + 1}" ${+v === i + 1 ? 'selected' : ''}>${i + 1}</option>`).join('');
  const strat = STRATS.find(s => s[0] === c.strategy) || STRATS[0];
  const modes = `<div class="card"><h3>How do you want to practise?</h3><p class="hint" style="margin:-4px 0 10px">Tick one or more. With several ticked, each sentence uses one of them at random.</p><div class="modes">${Object.entries(MODES).filter(([k]) => modeOn(k)).map(([k, m]) => `<button class="mode ${modesNow().includes(k) ? 'on' : ''}" data-act="cfg-mode" data-v="${k}" aria-pressed="${modesNow().includes(k)}"><b>${ic(modesNow().includes(k) ? 'check' : m.icon, 18)} ${m.name}</b><small>${fill(m.sub)}</small></button>`).join('')}</div>
      <div class="row" style="gap:6px;margin-top:10px"><button class="chip" data-act="cfg-modes-all">Select all</button></div></div>`;
  const which = `<div class="fgrid">
      <div class="row"><label class="f">Level from<select data-chg="cfg" data-k="lmin" data-num="1">${lvOpts(c.lmin)}</select></label><label class="f">to<select data-chg="cfg" data-k="lmax" data-num="1">${lvOpts(c.lmax)}</select></label></div>
      <div class="f"><span>Topics ${c.tags.length ? `<a href="#" data-act="cfg-cleartags">clear</a>` : '<span class="hint">(none selected means all)</span>'}</span>
        <div class="row" style="gap:6px">${S.tags.length ? S.tags.map(t => `<button class="chip ${c.tags.includes(t.tag) ? 'on' : ''}" data-act="cfg-tag" data-v="${esc(t.tag)}">${esc(t.tag)} ${t.n}</button>`).join('') : '<span class="muted">No tags yet</span>'}</div>
        ${c.tags.length > 1 ? `<div class="seg" style="width:fit-content"><button class="${c.tag_mode === 'any' ? 'on' : ''}" data-act="cfg-tagmode" data-v="any">Any of these</button><button class="${c.tag_mode === 'all' ? 'on' : ''}" data-act="cfg-tagmode" data-v="all">All of these</button></div>` : ''}</div>
      <label class="f">Pick sentences by<select data-chg="cfg" data-k="strategy" style="width:100%">${STRATS.map(s => `<option value="${s[0]}" ${c.strategy === s[0] ? 'selected' : ''}>${s[1]}</option>`).join('')}</select><span class="hint">${strat[2]}</span></label>
      ${needDays ? `<label class="f">Number of days<input class="input" type="number" min="1" max="365" value="${c.days}" data-chg="cfg" data-k="days" data-num="1" style="max-width:140px"></label>` : ''}</div>`;
  const opts = `
      <label class="f">Number of sentences<select data-chg="cfg" data-k="count" data-num="1" style="width:100%">${[10, 20, 30, 50, 100, 0].map(n => `<option value="${n}" ${+c.count === n ? 'selected' : ''}>${n || 'All that match'}</option>`).join('')}</select></label>
      <label class="f">Audio speed<select data-chg="pref" data-k="rate" data-num="1" style="width:100%">${[[.6, 'Slow (0.6x)'], [.8, 'Relaxed (0.8x)'], [1, 'Normal'], [1.2, 'Fast (1.2x)']].map(r => `<option value="${r[0]}" ${+P.rate === r[0] ? 'selected' : ''}>${r[1]}</option>`).join('')}</select></label>
      <label class="switch"><input type="checkbox" data-chg="cfg" data-k="shuffle" ${c.shuffle ? 'checked' : ''}> Shuffle the order</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="autoplay" ${P.autoplay ? 'checked' : ''}> Play audio automatically</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="autoAnswer" ${P.autoAnswer ? 'checked' : ''}> Play the answer when revealed</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="typeAnswer" ${P.typeAnswer ? 'checked' : ''}> Show a box to type my answer</label>
      <label class="switch"><input type="checkbox" data-chg="pref" data-k="requeue" ${P.requeue ? 'checked' : ''}> Ask missed sentences again at the end</label>`;
  const start = `<p id="cnt" class="muted">Counting…</p>
      <button class="btn primary lg" id="startbtn" data-act="start" disabled>${ic('play', 18)} Start session</button>`;
  putView(cols(fold('p-which', 'Which sentences', which) + fold('p-session', 'This session', `<div class="fgrid">${opts}</div>`), modes + `<div class="startbar">${start}</div>`));
  updateCount();
}
const updateCount = debounce(async () => {
  const el = $('#cnt'); if (!el) return;
  try { const r = await api('practice/queue', {method: 'POST', body: serverCfg({preview: true})}); const n = P.cfg.count > 0 ? Math.min(P.cfg.count, r.total) : r.total;
    el.innerHTML = r.total ? `<b>${r.total}</b> sentences match. This session: <b>${n}</b>.` : 'No sentences match. Try other filters.'; const b = $('#startbtn'); if (b) b.disabled = !r.total; }
  catch (e) { el.textContent = e.message; }
}, 150);
function beginSession(rows, modes) {
  SES = {queue: rows.slice(), i: 0, results: [], startedAt: Date.now(), requeued: new Set(), revealed: false, done: false, modes: modes || modesNow(), busy: false};
  AU.prefetch(rows[0]?.norwegian, LX.t); AU.prefetch(rows[1]?.norwegian, LX.t); prefetchMarks(rows.map(r => r.norwegian)); go('practice');
}


Object.assign(ACT, {
  'cfg-mode': b => { const k = b.dataset.v, now = modesNow(), a = P.cfg.modes = [...P.cfg.modes.filter(m => !modeOn(m)), ...now], i = a.indexOf(k);   /* modes this database cannot use stay ticked for the others */
    if (i < 0) a.push(k); else if (now.length > 1) a.splice(i, 1); else return toast('Keep at least one mode selected.');
    a.sort((x, y) => MODE_KEYS.indexOf(x) - MODE_KEYS.indexOf(y)); savePrefs(); renderSetup(); },
  'cfg-modes-all': () => { P.cfg.modes = MODE_KEYS.slice(); savePrefs(); renderSetup(); },
  'cfg-tag': b => { const t = b.dataset.v, a = P.cfg.tags, i = a.indexOf(t); i < 0 ? a.push(t) : a.splice(i, 1); savePrefs(); renderSetup(); },
  'cfg-cleartags': () => { P.cfg.tags = []; savePrefs(); renderSetup(); },
  'cfg-tagmode': b => { P.cfg.tag_mode = b.dataset.v; savePrefs(); renderSetup(); },
  start: async () => { const q = await api('practice/queue', {method: 'POST', body: serverCfg()}); if (!q.rows.length) return toast('No sentences match these settings.', 'bad'); beginSession(q.rows); }
});
Object.assign(CHG, {
  cfg: el => { const k = el.dataset.k; P.cfg[k] = el.type === 'checkbox' ? el.checked : el.dataset.num ? +el.value : el.value;
    if (P.cfg.lmin > P.cfg.lmax) { if (k === 'lmin') P.cfg.lmax = P.cfg.lmin; else P.cfg.lmin = P.cfg.lmax; }
    savePrefs(); k === 'strategy' || k === 'lmin' || k === 'lmax' ? renderSetup() : updateCount(); }
});
