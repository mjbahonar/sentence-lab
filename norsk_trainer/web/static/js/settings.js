'use strict';
/* Settings view: appearance, voice, databases.
   Needs: shell.js */
async function vSettings() {
  await refreshDbs();
  const sel = (k, opts) => `<select data-chg="pref" data-k="${k}">${opts.map(o => `<option value="${o[0]}" ${String(P[k]) === String(o[0]) ? 'selected' : ''}>${o[1]}</option>`).join('')}</select>`;
  $('#view').innerHTML = `<div class="grid2" style="margin-top:0">
   <div class="card"><h3>Appearance</h3><div class="seg">${[['auto', 'Automatic'], ['light', 'Light'], ['dark', 'Dark']].map(t => `<button class="${P.theme === t[0] ? 'on' : ''}" data-act="theme" data-v="${t[0]}">${t[1]}</button>`).join('')}</div>
     <h3 style="margin-top:22px">Dictionary</h3><label class="switch"><input type="checkbox" data-chg="dicttoggle" ${P.dict ? 'checked' : ''}> Use the dictionary (Words page, click words to look them up)</label>
     <p class="hint muted" style="margin-top:4px">Reads the dictionaries of Anki Card Generator. When it is off, the Words page is hidden and words in sentences are plain text.</p>
     <h3 style="margin-top:22px">Daily goal</h3><label class="f">Answers per day<input class="input" type="number" min="1" max="500" value="${P.goal}" data-chg="pref" data-k="goal" data-num="1" style="max-width:140px"></label></div>
   <div class="card"><h3>Voice</h3><div class="fgrid">
     <label class="f">Speech engine<span class="hint">Google Translate is free and needs internet. Browser voices work offline but vary by device.</span>${sel('engine', [['auto', S.info.edge ? 'Automatic (neural voices, then Google)' : 'Automatic (Google Translate)'], ['google', 'Google Translate'], ['browser', 'Browser voices']])}</label>
     ${S.info.edge ? `<label class="f">Norwegian voice${sel('voice', [['pernille', 'Pernille (female)'], ['iselin', 'Iselin (female)'], ['finn', 'Finn (male)']])}</label>` : '<p class="muted">Tip: run <b>pip install edge-tts</b> and restart for natural neural voices.</p>'}
     <div class="row"><button class="btn" data-play="Hei! Jeg lærer norsk." data-lang="no">${ic('volume', 16)} Test Norwegian</button><button class="btn danger" data-act="clearaudio">Delete saved audio</button></div><p class="hint">Audio is saved separately for each voice, so switching voices never plays an old recording.</p></div></div></div>
   <div class="card" style="margin-top:16px"><div class="row spread"><h3 style="margin:0">Databases</h3><button class="btn primary" data-act="newdb">${ic('plus', 16)} New database</button></div>
     <table class="tbl dbtbl" style="margin-top:8px"><tbody>${S.dbs.map(d => `<tr><td><b>${esc(d.name)}</b> ${d.name === S.db ? '<span class="pill new">In use</span>' : ''}</td><td>${d.sentences} sentences, ${d.practiced} practised</td><td class="muted">${(d.size / 1024).toFixed(0)} KB<br>${d.last_backup ? `backup ${esc(d.last_backup)} (${d.backups} kept)` : 'no backup yet'}</td>
       <td style="text-align:right;white-space:nowrap">${d.name === S.db ? '' : `<button class="btn sm" data-act="dbuse" data-n="${esc(d.name)}">Use</button> `}<button class="btn sm" data-act="dbrename" data-n="${esc(d.name)}">Rename</button> <a class="btn sm" href="/api/dbfile?db=${encodeURIComponent(d.name)}">Backup</a> <button class="btn sm danger" data-act="dbdel" data-n="${esc(d.name)}">Delete</button></td></tr>`).join('')}</tbody></table>
     <p class="muted" style="margin-top:10px">Files are stored in: ${esc(S.info.data_dir || '')}. A copy of every database is saved automatically once a day in its <b>backups</b> folder (the last 14 days are kept). To restore one, close the app and copy the backup file over the database file.</p></div>
   <div class="card" style="margin-top:16px"><h3 class="kbd-tip">Keyboard shortcuts in practice</h3><div class="kbd-tip"><div class="row" style="gap:18px 28px"><span><kbd>Space</kbd> show answer</span><span><kbd>1</kbd> or <kbd>→</kbd> got it</span><span><kbd>2</kbd> or <kbd>←</kbd> not yet</span><span><kbd>R</kbd> replay Norwegian</span><span><kbd>E</kbd> play English</span><span><kbd>S</kbd> star</span><span><kbd>H</kbd> hint</span></div></div>
     <p class="muted" style="margin-top:10px">Spaced repetition: a right answer moves a sentence up one box (reviews after 1, 3, 7, 14, 30 and 60 days). A wrong answer moves it down two boxes and brings it back in 10 minutes.</p></div>`;
}


Object.assign(ACT, {
  theme: b => { P.theme = b.dataset.v; savePrefs(); applyTheme(); vSettings(); },
  dbuse: async b => { S.db = b.dataset.n; LS.set('db', S.db); renderShell(); SES = null; route(); },
  dbrename: async b => { const n = await askText('Rename database', 'New name', b.dataset.n); if (!n) return; const r = await api('dbs/rename', {method: 'POST', body: {name: b.dataset.n, new: n}}); if (S.db === b.dataset.n) { S.db = r.name; LS.set('db', S.db); } await refreshDbs(); renderShell(); route(); },
  dbdel: async b => { if (!await confirmBox('Delete database', `“${esc(b.dataset.n)}” and all its progress will be deleted. Download a backup first if you are unsure.`, 'Delete database', true)) return; await api('dbs/delete', {method: 'POST', body: {name: b.dataset.n}}); await refreshDbs(); SES = null; renderShell(); route(); },
  clearaudio: async () => { if (await confirmBox('Delete saved audio', 'Audio is created again the next time you play a sentence.', 'Delete', true)) { const r = await api('audio/clear', {method: 'POST'}); toast(`${r.removed} audio files deleted`); } }
});
