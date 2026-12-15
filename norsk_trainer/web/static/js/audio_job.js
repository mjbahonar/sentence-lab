'use strict';
/* Making audio in the background: the "Make audio" dialog, the progress chip in the top bar (on every page)
   and the details window behind it. The server makes one file at a time (tts.py, AJOB); new work joins the queue.
   Needs: ui.js, shell.js */
const LANGS = {no: 'Norwegian', en: 'English'};
const AUJ = {st: null, loop: null, hide: false};
const audioEngine = () => ({engine: P.engine === 'browser' ? 'auto' : P.engine, voice: P.voice});
const nFiles = n => `${n} file${n === 1 ? '' : 's'}`;
const left = s => s < 50 ? 'less than a minute left' : `about ${Math.round(s / 60) || 1} min left`;

/* Ask which languages, showing how many files are ready and how many would be made. target: {} (all), {ids} or {all_matching, filter} */
async function audioDialog(target = {}) {
  const c = await api('audio/generate', {method: 'POST', body: {...target, ...audioEngine(), preview: true}});
  if (!c.no.missing && !c.en.missing) return toast(`All audio of ${c.sentences === 1 ? 'this sentence' : `these ${c.sentences} sentences`} is saved already.`, 'ok');
  const line = l => `<label class="switch aulang"><input type="checkbox" data-l="${l}" ${c[l].missing ? 'checked' : 'disabled'}><span><b>${LANGS[l]}</b><span class="hint">${c[l].missing ? `${nFiles(c[l].missing)} to make` : 'nothing to make'} · ${c[l].ready} of ${c[l].texts} ready</span></span></label>`;
  const langs = await modal({title: 'Make audio', body: `<p class="muted">For ${c.sentences} sentence${c.sentences === 1 ? '' : 's'} of “${esc(S.db)}”. Files that are already saved are skipped. You can keep using the app meanwhile.</p>${line('no')}${line('en')}`,
    actions: [{label: 'Cancel', value: null}, {label: 'Make audio', cls: 'primary', collect: el => { const v = $$('[data-l]:checked', el).map(x => x.dataset.l); if (!v.length) { toast('Choose a language.', 'bad'); return false; } return v; }}]});
  if (langs) await startAudio({...target, langs});
}
async function startAudio(body) {
  const r = await api('audio/generate', {method: 'POST', body: {...body, ...audioEngine()}});
  if (!r.total) { toast('This audio is saved already, or is being made.', 'ok'); return; }
  toast('Making audio: ' + Object.entries(r.langs).map(([l, n]) => `${n} ${LANGS[l]}`).join(', '));
  return pollAudio();
}
/* Follow the job until it ends; every caller waits for the same loop. */
function pollAudio() { AUJ.hide = false; return AUJ.loop = AUJ.loop || followAudio().finally(() => { AUJ.loop = null; }); }
async function followAudio() {
  for (let miss = 0; ;) {
    try { AUJ.st = await api('audio/status'); miss = 0; } catch (e) { if (++miss > 5) { AUJ.st = null; drawAudio(); throw e; } await sleep(2000); continue; }
    drawAudio();
    if (!AUJ.st.running) break;
    await sleep(800);
  }
  const s = AUJ.st, made = audioParts(s, n => n.done).join(', ');
  if (s.stopped === 'cancelled') toast(`Stopped. ${made || 'No audio'} made.`);
  else if (s.failed) toast(`${nFiles(s.failed)} could not be made. Click the audio button at the top for details.`, 'bad');
  else toast(`Audio is ready: ${made}`, 'ok');
  if (!s.failed) setTimeout(() => { if (AUJ.st === s) { AUJ.hide = true; drawAudio(); } }, 6000);
  if (S.view === 'dashboard') route(); else if (S.view === 'library') loadLib(); else if (S.view === 'anki') loadAk();
}
const audioParts = (s, f) => Object.keys(LANGS).filter(l => s.langs[l] && f(s.langs[l])).map(l => `${f(s.langs[l])} ${LANGS[l]}`);
function drawAudio() {
  const el = $('#auchip'), s = AUJ.st; if (!el) return;
  el.hidden = !s || !s.total || AUJ.hide;
  if (!el.hidden) {
    const done = s.done + s.failed;
    el.className = 'auchip' + (s.running ? '' : s.failed ? ' bad' : ' ok');
    el.innerHTML = `${ic(s.running ? 'volume' : s.failed ? 'x' : 'check', 16)}<span class="aulong">${Object.keys(LANGS).filter(l => s.langs[l]).map(l => `${LANGS[l]} <b>${s.langs[l].done}/${s.langs[l].total}</b>`).join(' · ')}</span><span class="aushort"><b>${s.done}/${s.total}</b></span><i class="bar"><i style="width:${pct(done, s.total)}%"></i></i>`;
  }
  const box = $('#aujob'); if (box) { const open = box.querySelector('.aufail')?.open; box.innerHTML = audioDetails(s); if (open && box.querySelector('.aufail')) box.querySelector('.aufail').open = true; }
}
function audioDetails(s) {
  if (!s || !s.total) return '<p class="muted">No audio is being made.</p>';
  const done = s.done + s.failed, rest = done ? s.seconds / done * (s.total - done) : 0;
  const head = s.running ? `Making audio for “${esc(s.db)}”${done > 2 ? `, ${left(rest)}` : ''}` : s.stopped === 'cancelled' ? 'Stopped' : s.stopped === 'offline' ? 'Stopped after several failures in a row. Check your internet connection.' : s.failed ? 'Finished, but some files could not be made' : 'All audio is ready';
  return `<p><b>${head}</b></p>
    ${Object.keys(LANGS).filter(l => s.langs[l]).map(l => { const n = s.langs[l]; return `<div class="auline"><span>${LANGS[l]}</span><div class="bar"><i style="width:${pct(n.done, n.total)}%"></i></div><span><b>${n.done}</b> of ${n.total}${n.failed ? ` · <span class="aubad">${n.failed} failed</span>` : ''}</span></div>`; }).join('')}
    ${s.current ? `<p class="muted aunow">${LANGS[s.current.lang]}: ${esc(s.current.text)}</p>` : ''}
    ${s.failed ? `<details class="aufail"><summary>What failed</summary><p class="hint">${esc(s.message)}</p><ul>${s.failed_items.map(f => `<li>${esc(f.text)} <span class="muted">${LANGS[f.lang]}</span></li>`).join('')}${s.can_retry > s.failed_items.length ? `<li class="muted">and ${s.can_retry - s.failed_items.length} more</li>` : ''}</ul></details>` : ''}
    <div class="row">${s.running ? '<button class="btn sm" data-act="austop">Stop</button>' : s.can_retry ? `<button class="btn sm primary" data-act="auretry">${ic('rotate', 14)} Try ${nFiles(s.can_retry)} again</button>` : ''}</div>`;
}
/* after a page reload: a job may still be running */
async function resumeAudio() { try { const s = await api('audio/status'); if (s.running) pollAudio(); } catch {} }

Object.assign(ACT, {
  auopen: () => { modal({title: 'Audio', body: `<div id="aujob">${audioDetails(AUJ.st)}</div>`, actions: [{label: 'Close', value: null}]}).then(() => { if (AUJ.st && !AUJ.st.running) { AUJ.hide = true; drawAudio(); } }); },
  austop: async b => { b.disabled = true; await api('audio/cancel', {method: 'POST'}); },
  auretry: async b => { b.disabled = true; const r = await api('audio/retry', {method: 'POST'}); if (r.total) pollAudio(); },
  audall: () => audioDialog({})
});
