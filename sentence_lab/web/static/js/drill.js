'use strict';
/* The "MP3 drill" window: one audio file of the chosen sentences for listening and repeating away from the screen.
   Needs: library.js, audio_job.js */
const DR = {target: null, plan: null, run: 0};
const DR_DEF = {style: 'repeat', translation: 'after', repeats: 2, pause: 1.5, slow: false, order: 'list', limit: 30};
const DR_STYLES = [['repeat', 'Listen and repeat', 'Sentence, a pause to say it, and again'], ['recall', 'Say it yourself', '{s} first, a pause to say it in {t}, then the answer'], ['listen', 'Just listen', 'Sentences one after the other, without long pauses']];
const drillOpts = () => { const o = {...DR_DEF, ...P.drill}; if (!LX.s) { o.translation = 'none'; if (o.style === 'recall') o.style = 'repeat'; } return o; };
const drTime = s => s < 60 ? `${s} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min`;

async function drillDialog(target) {
  DR.target = target; DR.plan = null; const run = ++DR.run;
  modal({title: 'MP3 drill', wide: true, body: '<div id="drill" class="drill"></div>', actions: [], onOpen: () => { drawDrill(); drillPlan(); }}).then(() => { if (DR.run === run) DR.run++; });
  const s = await api('drill/status'); if (s.running && run === DR.run) followDrill();
}
function drawDrill() {
  const o = drillOpts(), p = DR.plan, el = $('#drill'); if (!el) return;
  const sel = (k, list, num) => `<select data-chg="drset" data-k="${k}" ${num ? 'data-num="1"' : ''}>${list.map(([v, t]) => `<option value="${v}" ${v === o[k] ? 'selected' : ''}>${t}</option>`).join('')}</select>`;
  const n = p?.selected || 0, limits = [10, 20, 30, 50, 100, 200].filter(x => !p || x < n).map(x => [x, `${x} sentences`]);
  if (o.limit && !limits.some(x => x[0] === o.limit) && !p) limits.push([o.limit, `${o.limit} sentences`]);
  limits.push([0, p ? `All ${n} sentences` : 'All of them']);
  const shown = limits.some(x => x[0] === o.limit) ? o.limit : 0;
  el.innerHTML = `<p class="muted">One audio file for a walk or the car, made of the sentences you chose.</p>
    <div class="modes">${DR_STYLES.filter(x => LX.s || x[0] !== 'recall').map(x => `<button class="mode ${o.style === x[0] ? 'on' : ''}" data-act="drstyle" data-v="${x[0]}" aria-pressed="${o.style === x[0]}"><b>${x[1]}</b><small>${fill(x[2])}</small></button>`).join('')}</div>
    <div class="drgrid">
      <label class="f">How many<select data-chg="drset" data-k="limit" data-num="1">${limits.map(([v, t]) => `<option value="${v}" ${v === shown ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label class="f">Order${sel('order', [['list', 'As they were added'], ['level', 'Easy to hard'], ['random', 'Random']])}</label>
      <label class="f">Play each ${tName()} sentence${sel('repeats', [[1, 'once'], [2, '2 times'], [3, '3 times'], [4, '4 times'], [5, '5 times']], 1)}</label>
      ${o.style === 'listen' ? '' : `<label class="f">Pause to speak${sel('pause', [[1, 'Short'], [1.5, 'Normal'], [2.2, 'Long'], [3, 'Very long']], 1)}</label>`}
      ${LX.s && o.style !== 'recall' ? `<label class="f">${sName()} translation${sel('translation', [['after', 'After the sentence'], ['before', 'Before the sentence'], ['none', 'Leave it out']])}</label>` : ''}
    </div>
    <label class="switch"><input type="checkbox" data-chg="drset" data-k="slow" ${o.slow && p?.ffmpeg !== false ? 'checked' : ''} ${p?.ffmpeg === false ? 'disabled' : ''}> Play it slowly first${p?.ffmpeg === false ? '<span class="hint">&nbsp;(needs the free program ffmpeg)</span>' : ''}</label>
    <div class="drfoot"><span class="muted" id="drsum">${p ? `${p.sentences} sentence${p.sentences === 1 ? '' : 's'}, about <b>${drTime(p.seconds)}</b>${p.missing ? ` · ${nFiles(p.missing)} of audio will be made first` : ''}` : 'Counting…'}</span>
      <button class="btn primary lg" data-act="drmake" ${p && p.sentences ? '' : 'disabled'}>${ic('download', 18)} Make MP3</button></div>`;
}
const drillBody = () => ({...DR.target, ...drillOpts(), ...audioEngine()});
async function drillPlan() { const run = DR.run, n = DR.n = (DR.n || 0) + 1, p = await api('drill/plan', {method: 'POST', body: drillBody()}); if (run === DR.run && n === DR.n) { DR.plan = p; drawDrill(); } }
async function followDrill() {
  const run = DR.run;
  for (;;) {
    const s = await api('drill/status'), el = $('#drill'); if (!el || run !== DR.run) return;
    if (!s.running) {
      if (s.error) { drawDrill(); return s.error === 'Cancelled' ? undefined : toast(s.error, 'bad'); }
      const url = (k, play) => '/api/drill/file?' + new URLSearchParams({kind: k, t: Date.now(), ...(play ? {play: 1} : {})});
      el.innerHTML = `<div class="drdone">${ic('check', 30)}<h3>${esc(s.filename)}.mp3</h3><p class="muted">${s.sentences} sentence${s.sentences === 1 ? '' : 's'} · ${drTime(s.seconds)} · ${(s.size / 1048576).toFixed(1)} MB${s.failed ? ` · <span class="aubad">${s.failed} left out, their audio could not be made</span>` : ''}${s.replaced ? ` · ${s.replaced} real recordings replaced by the voice (ffmpeg is needed for them)` : ''}</p>
        <audio controls id="draudio"></audio>
        <div class="row" style="justify-content:center"><a class="btn primary" href="${url('mp3')}" download>${ic('download', 16)} Download MP3</a><a class="btn" href="${url('lrc')}" download title="Music players show the sentences while they play">Text for players (.lrc)</a><button class="btn ghost" data-act="dragain">Make another</button></div></div>`;
      const b = await (await fetch(url('mp3', true))).blob(), a = $('#draudio'); if (a) a.src = URL.createObjectURL(b);     /* whole file in memory, so seeking works */
      return;
    }
    el.innerHTML = `<div class="drdone"><h3>${s.phase === 'pack' ? 'Joining the sentences' : 'Collecting the audio'}</h3><div class="bar"><i style="width:${pct(s.done, s.total)}%"></i></div><p class="muted">${s.done} of ${s.total} sentences</p><button class="btn sm" data-act="drstop">Stop</button></div>`;
    await sleep(500);
  }
}
Object.assign(ACT, {
  drillall: () => drillDialog({all_matching: true, filter: libFilter()}),
  drstyle: b => { P.drill = {...drillOpts(), style: b.dataset.v}; savePrefs(); drawDrill(); return drillPlan(); },
  drmake: async () => { AU.stop(); await api('drill/start', {method: 'POST', body: drillBody()}); return followDrill(); },
  drstop: () => api('drill/cancel', {method: 'POST', body: {}}),
  dragain: () => { drawDrill(); return drillPlan(); }
});
CHG.drset = el => { P.drill = {...drillOpts(), [el.dataset.k]: el.type === 'checkbox' ? el.checked : el.dataset.num ? +el.value : el.value}; savePrefs(); return drillPlan(); };
