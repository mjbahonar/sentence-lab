'use strict';
/* Settings view: appearance, voice, databases, backups, moving data and progress.
   Needs: shell.js */
async function vSettings() {
  const here = onPage('settings'); if (!here()) return;
  await refreshDbs();
  let bk = {settings: {every: 'week', keep: 5}, backups: []};
  if (S.db) try { bk = await api('backups'); } catch { /* shown without the list */ }
  if (!here()) return;
  const kb = n => n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB';
  const when = ts => new Date(ts * 1000).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'});
  const kind = {auto: 'Backup', 'before-restore': 'Before a restore', 'before-reset': 'Before a reset'};
  const sel = (k, opts) => `<select data-chg="pref" data-k="${k}">${opts.map(o => `<option value="${o[0]}" ${String(P[k]) === String(o[0]) ? 'selected' : ''}>${o[1]}</option>`).join('')}</select>`;
  const look = `<div class="skins">${SKINS.map(k => `<button class="skin ${P.skin === k[0] ? 'on' : ''}" data-act="skin" data-v="${k[0]}" aria-pressed="${P.skin === k[0]}"><span class="skpic sk-${k[0]}" aria-hidden="true"><i></i><i></i><i></i></span><b>${k[1]}</b><small>${k[2]}</small></button>`).join('')}</div>
     <div class="seg">${[['auto', 'Automatic'], ['light', 'Light'], ['dark', 'Dark']].map(t => `<button class="${P.theme === t[0] ? 'on' : ''}" data-act="theme" data-v="${t[0]}">${t[1]}</button>`).join('')}</div>`;
  const dict = `<label class="switch"><input type="checkbox" data-chg="dicttoggle" ${P.dict ? 'checked' : ''}> Use the dictionary (Words page, click words to look them up)</label>
     <p class="hint muted" style="margin-top:4px">Reads the Norwegian dictionaries of Anki Card Generator; their folder is under Programs and folders. When it is off, the Words page is hidden and words in sentences are plain text.</p>`;
  const voiceSel = l => {
    const vs = LX.info(l).voices, now = voiceOf(l), test = `<button class="icon-btn" data-act="voicetest" data-l="${l}" title="Hear this voice" aria-label="Hear the ${LX.name(l)} voice">${ic('volume', 16)}</button>`;
    return `<div class="f"><label class="f" for="vs-${l}">${LX.name(l)} voice</label>${S.info.edge && vs.length ? `<div class="row" style="gap:6px;flex-wrap:nowrap"><select id="vs-${l}" data-chg="voice" data-l="${l}" style="flex:1;min-width:0">${vs.map(v => `<option value="${v[0]}" ${v[0] === now ? 'selected' : ''}>${esc(voiceLabel(l, v))}</option>`).join('')}</select>${test}</div>`
      : `<div class="row spread" style="flex-wrap:nowrap"><span class="hint">${LX.info(l).google ? 'Google Translate' : vs.length ? 'Needs edge-tts' : 'No online voice, only the browser’s'}</span>${test}</div>`}</div>`; };
  const goal = `<label class="f">Answers per day<input class="input" type="number" min="1" max="500" value="${P.goal}" data-chg="pref" data-k="goal" data-num="1" style="max-width:140px"></label>`;
  const voice = `<div class="fgrid">
     <label class="f">Speech engine<span class="hint">Automatic takes the most natural voice there is. Making audio needs internet, saved audio plays offline. Browser voices never need it, but sound different on every device.</span>${sel('engine', [['auto', S.info.edge ? 'Automatic (neural voices, then Google)' : 'Automatic (Google Translate)'], ['google', 'Google Translate'], ['browser', 'Browser voices']])}</label>
     ${S.db ? LX.codes.map(voiceSel).join('') : ''}${S.info.edge ? '' : '<p class="muted">Tip: install <b>Natural voices</b> under Programs and folders.</p>'}
     <div class="row"><button class="btn danger" data-act="clearaudio">Delete saved audio</button></div><p class="hint">Audio is saved inside the database, separately for each voice, so switching voices never plays an old recording. Real recordings you imported are never deleted.</p></div>`;
  const langs = S.db ? `<p style="margin:0"><b>${esc(pairName(LX.db))}</b></p><p class="hint muted">Every database has its own languages.</p><button class="btn sm" data-act="dblang" data-n="${esc(S.db)}">Change languages</button>` : '';
  const rest = `
   <div class="card" style="margin-top:16px"><h3>Programs and folders</h3><p class="muted">Everything the app can use. Install it here, or choose it if you already have it.</p>${suBox()}</div>
   <div class="card" style="margin-top:16px"><div class="row spread"><h3 style="margin:0">Databases</h3><div class="row"><label class="btn">${ic('upload', 16)} Import database<input type="file" accept=".db" data-chg="dbimport" hidden></label><button class="btn primary" data-act="newdb">${ic('plus', 16)} New database</button></div></div>
     <table class="tbl dbtbl" style="margin-top:8px"><tbody>${S.dbs.map(d => `<tr><td><b>${esc(d.name)}</b> ${d.name === S.db ? '<span class="pill new">In use</span>' : ''}<br><span class="muted">${esc(pairName(d))}</span></td><td>${d.sentences} sentences, ${d.practiced} practised</td><td class="muted">${kb(d.size)}<br>${d.last_backup ? `backup ${esc(d.last_backup)}` : 'no backup yet'}</td>
       <td style="text-align:right;white-space:nowrap">${d.name === S.db ? '' : `<button class="btn sm" data-act="dbuse" data-n="${esc(d.name)}">Use</button> `}<button class="btn sm" data-act="dbrename" data-n="${esc(d.name)}">Rename</button> <button class="btn sm" data-act="dbexport" data-n="${esc(d.name)}">${ic('download', 14)} Export</button> <button class="btn sm danger" data-act="dbdel" data-n="${esc(d.name)}">Delete</button></td></tr>`).join('')}</tbody></table>
     <p class="muted" style="margin-top:10px">Each database is <b>one file</b> with everything in it: sentences, progress, My words, Anki decks and audio. To move to another computer, <b>Export</b> it there and use <b>Import database</b> (or copy the file from the <b>databases</b> folder in <code>${esc(S.info.data_dir || '')}</code>).</p></div>
   ${S.db ? `<div class="grid2" style="margin-top:16px">
   <div class="card"><h3>Backups of “${esc(S.db)}”</h3>
     <div class="fgrid"><label class="f">Automatic backup<div class="seg">${[['day', 'Every day'], ['week', 'Every week'], ['off', 'Off']].map(t => `<button class="${bk.settings.every === t[0] ? 'on' : ''}" data-act="bkevery" data-v="${t[0]}">${t[1]}</button>`).join('')}</div></label>
       <label class="f">Keep the last<input class="input" type="number" min="1" max="100" value="${bk.settings.keep}" data-chg="bkkeep" style="max-width:110px"></label></div>
     <p class="hint muted">Backups have the sentences, progress, words, decks and real recordings, but no voice audio (it is made again when needed), so they stay small. They apply to every database.</p>
     <div class="row" style="margin:6px 0 10px"><button class="btn" data-act="bknow">${ic('check', 16)} Back up now</button></div>
     ${bk.backups.length ? `<table class="tbl bktbl"><tbody>${bk.backups.map(b => `<tr><td><b>${when(b.date)}</b><br><span class="muted">${kind[b.kind] || 'Backup'} · ${kb(b.size)}</span></td><td class="muted">${b.damaged ? 'damaged' : `${b.sentences} sentences, ${b.practiced} practised`}</td>
       <td style="text-align:right;white-space:nowrap"><button class="btn sm" data-act="bkrestore" data-f="${esc(b.file)}" ${b.damaged ? 'disabled' : ''}>Restore</button> <a class="btn sm" href="/api/backups/file?${new URLSearchParams({db: S.db, file: b.file})}" aria-label="Download">${ic('download', 14)}</a></td></tr>`).join('')}</tbody></table>` : '<p class="muted">No backups yet.</p>'}</div>
   <div class="card"><h3>Progress of “${esc(S.db)}”</h3>
     <p class="muted">Your practice history and review schedule, stars and My words. Export it as a small file to keep it or to bring it to another database with the same sentences (they are matched by their text).</p>
     <div class="row" style="margin:10px 0 18px"><button class="btn" data-act="progexport">${ic('download', 16)} Export progress</button><label class="btn">${ic('upload', 16)} Import progress<input type="file" accept=".json" data-chg="progimport" hidden></label></div>
     <h3>Start again</h3><p class="muted">Forget all practice of this database: every sentence becomes new. Sentences, audio and Anki decks stay. A backup is made first, so you can undo it with Restore.</p>
     <div class="row" style="margin-top:10px"><button class="btn danger" data-act="progreset">Reset progress…</button></div></div></div>` : ''}
   <div class="card" style="margin-top:16px"><h3 class="kbd-tip">Keyboard shortcuts in practice</h3><div class="kbd-tip"><div class="row" style="gap:18px 28px"><span><kbd>Space</kbd> show answer</span><span><kbd>1</kbd> or <kbd>→</kbd> got it</span><span><kbd>2</kbd> or <kbd>←</kbd> not yet</span><span><kbd>R</kbd> replay the sentence</span><span><kbd>E</kbd> play the translation</span><span><kbd>S</kbd> star</span><span><kbd>H</kbd> hint</span><span><kbd>V</kbd> (or <kbd>Space</kbd> in the empty box) say the answer</span><span><kbd>P</kbd> shadow the sentence after the answer</span></div><p class="muted" style="margin:10px 0 0">In Shadowing: <kbd>Space</kbd> record or stop, <kbd>R</kbd> speaker, <kbd>M</kbd> your voice, <kbd>B</kbd> both, <kbd>L</kbd> loop, <kbd>K</kbd> check my words.</p></div>
     <p class="muted" style="margin-top:10px">Spaced repetition: a right answer moves a sentence up one box (reviews after 1, 3, 7, 14, 30 and 60 days). A wrong answer moves it down two boxes and brings it back in 10 minutes.</p></div>`;
  putView(cols(fold('s-look', 'Appearance', look) + (langs ? fold('s-lang', 'Languages', langs) : '') + fold('s-voice', 'Voices', voice) + fold('s-speech', 'Speech recognition', '<div id="srset"><p class="hint muted">Looking for Whisper…</p></div>') + fold('s-goal', 'Daily goal', goal) + (LX.t === 'no' ? fold('s-dict', 'Dictionary', dict) : ''), rest));
  drawSpeech(); suLoad().catch(() => {});
}


/* the default Whisper model of every language in use; filled in later, because looking for Whisper can take a few seconds */
async function drawSpeech() {
  let d; try { d = await api('speech'); } catch (e) { d = null; }
  const box = $('#srset'); if (!box) return;
  if (!d || !d.package || !d.models.length) return void (box.innerHTML = '<p class="hint muted">Whisper checks what you say in Shadowing and Translate. It is not ready yet.</p><button class="btn sm" data-act="say-help">Get it</button>');
  const langs = [...new Set([...LX.codes, ...S.dbs.flatMap(x => [x.target, x.translation])])].filter(Boolean), auto = l => d.auto[l] || d.auto[''], note = m => m.startsWith('nb-whisper-') ? m + ' (Norwegian only)' : m;
  box.innerHTML = `<div class="fgrid"><p class="hint muted" style="margin:0">Which Whisper model hears you in each language. In Shadowing you can pick another one for a while.</p>
    ${langs.map(l => { const own = d.models.includes(P.models[l]) ? P.models[l] : ''; return `<label class="f">${esc(LX.name(l))}<select data-chg="srmodel" data-l="${esc(l)}"><option value="">Automatic: ${esc(auto(l))}</option>${d.models.filter(m => l === 'no' || !m.startsWith('nb-whisper-') || m === own).map(m => `<option value="${esc(m)}" ${m === own ? 'selected' : ''}>${esc(note(m))}</option>`).join('')}</select></label>`; }).join('')}</div>`;
}
CHG.srmodel = el => { P.models = {...P.models, [el.dataset.l]: el.value}; delete shPicked[el.dataset.l]; savePrefs(); toast('Saved', 'ok'); };

/* what a voice says when it is tested; in other languages it reads a sentence of the database */
const HELLO = {no: 'Hei! Jeg lærer norsk.', en: 'Hello! This is how I sound.'};
Object.assign(ACT, {
  voicetest: async b => {
    const l = b.dataset.l, col = l === LX.t ? 'norwegian' : 'english', text = HELLO[l] || (await api('sentences', {params: {size: 50}})).rows.map(r => r[col]).find(Boolean);
    return text ? AU.play(text, l, b) : toast('Add a sentence first, then this voice can read it.');
  },
  skin: b => { P.skin = b.dataset.v; savePrefs(); applyTheme(); vSettings(); },
  theme: b => { P.theme = b.dataset.v; savePrefs(); applyTheme(); vSettings(); },
  dbuse: async b => { S.db = b.dataset.n; LS.set('db', S.db); leaveDb(); renderShell(); route(); },
  dbrename: async b => { const n = await askText('Rename database', 'New name', b.dataset.n); if (!n) return; const r = await api('dbs/rename', {method: 'POST', body: {name: b.dataset.n, new: n}}); if (S.db === b.dataset.n) { S.db = r.name; LS.set('db', S.db); } await refreshDbs(); renderShell(); route(); },
  dbdel: async b => { if (!await confirmBox('Delete database', `“${esc(b.dataset.n)}” and all its progress will be deleted. Download a backup first if you are unsure.`, 'Delete database', true)) return; await api('dbs/delete', {method: 'POST', body: {name: b.dataset.n}}); if (S.db === b.dataset.n) leaveDb(); await refreshDbs(); renderShell(); route(); },
  clearaudio: async () => { if (await confirmBox('Delete saved audio', `The voice audio of “${esc(S.db)}” is deleted and created again the next time you play a sentence. Real recordings you imported stay.`, 'Delete', true)) { const r = await api('audio/clear', {method: 'POST'}); toast(`${r.removed} audio clips deleted`); vSettings(); } },
  dbexport: async b => {
    const r = await modal({title: `Export “${b.dataset.n}”`, body: `<p class="muted">One .db file you can open on another computer with <b>Import database</b>.</p>
      <label class="switch"><input type="checkbox" id="xprog" checked> My progress (practice history, stars, My words)</label>
      <label class="switch" style="margin-top:8px"><input type="checkbox" id="xaudio" checked> Voice audio (bigger file, but no downloading on the other computer)</label>
      <p class="hint muted" style="margin-top:10px">Sentences, Anki decks and real recordings are always included. Without progress the file is a clean copy to share or to start again.</p>`,
      actions: [{label: 'Cancel'}, {label: 'Export', cls: 'primary', collect: el => ({p: $('#xprog', el).checked, a: $('#xaudio', el).checked})}]});
    if (!r) return;
    location.href = '/api/export/db?' + new URLSearchParams({db: b.dataset.n, progress: r.p ? '1' : '0', audio: r.a ? '1' : '0'});
  },
  bkevery: async b => { await api('backups/settings', {method: 'POST', body: {every: b.dataset.v}}); toast('Saved', 'ok'); vSettings(); },
  bknow: async () => { await api('backups/now', {method: 'POST'}); toast('Backup made', 'ok'); vSettings(); },
  bkrestore: async b => {
    if (!await confirmBox('Restore backup', `“${esc(S.db)}” goes back to this backup. Practice since then is lost, but a copy of the current state is made first (“Before a restore”), so you can come back to it. Voice audio is kept.`, 'Restore', true)) return;
    await api('backups/restore', {method: 'POST', body: {file: b.dataset.f}}); leaveDb(); W.marks.clear(); toast('Backup restored', 'ok'); vSettings();
  },
  progexport: () => { location.href = '/api/export/progress?' + new URLSearchParams({db: S.db}); },
  progreset: async () => {
    const r = await modal({title: `Reset progress of “${S.db}”`, body: `<p>Every sentence becomes <b>new</b>: the practice history, accuracy and review dates are deleted. Sentences, audio and Anki decks stay.</p>
      <label class="switch"><input type="checkbox" id="rwords"> Also forget My words (to learn / known)</label>
      <label class="switch" style="margin-top:8px"><input type="checkbox" id="rstars"> Also remove the stars</label>
      <p class="hint muted" style="margin-top:10px">A backup is made first: Restore brings everything back.</p>`,
      actions: [{label: 'Cancel'}, {label: 'Reset progress', cls: 'danger', collect: el => ({words: $('#rwords', el).checked, stars: $('#rstars', el).checked})}]});
    if (!r) return;
    const x = await api('progress/reset', {method: 'POST', body: r}); SES = null; W.marks.clear();
    toast(`Progress reset (${x.answers} answers removed). A backup was made first.`, 'ok'); vSettings();
  }
});
Object.assign(CHG, {
  voice: el => { if (el.dataset.l === 'no') P.voice = el.value; else P.voices = {...P.voices, [el.dataset.l]: el.value}; savePrefs(); },
  bkkeep: async el => { const n = +el.value; if (!(n >= 1 && n <= 100)) return toast('Keep between 1 and 100 backups', 'bad'); await api('backups/settings', {method: 'POST', body: {keep: n}}); toast('Saved', 'ok'); },
  dbimport: async el => {
    const f = el.files[0]; el.value = ''; if (!f) return;
    try {
      const r = await fetch('/api/import/db?' + new URLSearchParams({filename: f.name}), {method: 'POST', body: f}), j = await r.json();
      if (!r.ok) throw new Error(j.error);
      S.db = j.name; LS.set('db', S.db); leaveDb(); await refreshDbs(); renderShell(); toast(`Imported as “${j.name}”`, 'ok'); route();
    } catch (e) { toast(e.message, 'bad'); }
  },
  progimport: async el => {
    const f = el.files[0]; el.value = ''; if (!f) return;
    try {
      const r = await fetch('/api/import/progress?' + new URLSearchParams({db: S.db}), {method: 'POST', body: f}), j = await r.json();
      if (!r.ok) throw new Error(j.error);
      SES = null; W.marks.clear();
      await modal({title: 'Progress imported', body: `<p><b>${j.sentences}</b> sentences got their progress (${j.answers} new answers)${j.words ? `, ${j.words} words in My words` : ''}.</p>
        ${j.missing ? `<p class="muted">${j.missing} sentences of the file are not in this database, for example:</p><ul>${j.missing_examples.map(t => `<li>${esc(t)}</li>`).join('')}</ul>` : ''}`, actions: [{label: 'OK', cls: 'primary'}]});
      vSettings();
    } catch (e) { toast(e.message, 'bad'); }
  }
});
