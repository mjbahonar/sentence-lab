'use strict';
/* Import view: upload Excel/CSV, check column mapping, import.
   Needs: shell.js */
let IMP = null;
const colName = i => (i >= 26 ? colName(Math.floor(i / 26) - 1) : '') + String.fromCharCode(65 + i % 26);
/* a file that is dropped next to the box: without this the browser would leave the app and open the file */
for (const ev of ['dragover', 'drop']) document.addEventListener(ev, e => {
  if (e.defaultPrevented || ![...(e.dataTransfer?.types || [])].includes('Files')) return;
  e.preventDefault(); if (ev === 'drop' && S.view === 'import' && !$('.overlay') && e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]);
});
function vImport() {
  IMP = null;
  $('#view').innerHTML = `<div class="steps"><div class="card"><h3>Add sentences to “${esc(S.db)}”</h3><p class="sub">Choose an Excel (.xlsx) or CSV file, or a <b>.zip from Sub Studio</b> (sentences with their real audio). One row is one sentence. Columns called <b>${tName()}</b>${LX.s ? `, <b>${sName()}</b>` : ''}, <b>Tags</b> and <b>Level</b> are found automatically, and you can check everything before it is added.${LX.s ? '' : ' A plain text file with one sentence per line works too.'}</p>
    <label class="drop" id="drop">${ic('upload', 38)}<b>Drop your file here or click to choose</b><span class="muted">Sentences that already exist are skipped, so importing twice is safe.</span><input type="file" id="file" accept=".xlsx,.xlsm,.csv,.tsv,.txt,.zip" hidden></label></div></div>`;
  const drop = $('#drop');
  ['dragover', 'dragenter'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', e => e.dataTransfer.files[0] && uploadFile(e.dataTransfer.files[0]));
  $('#file').addEventListener('change', e => e.target.files[0] && uploadFile(e.target.files[0]));
}
async function uploadFile(f) {
  const db = S.db;
  try { const r = await fetch('/api/import/preview?' + new URLSearchParams({filename: f.name, db: S.db}), {method: 'POST', body: f}), j = await r.json(); if (!r.ok) throw new Error(j.error);
    if (S.view !== 'import' || db !== S.db) return;
    IMP = Object.assign(j, {dupes: 'skip', extra: '', dlevel: 1}); drawImport(); } catch (e) { toast(e.message, 'bad'); }
}
async function reparse(params) {
  const r = await api('import/preview', {method: 'POST', body: '', raw: true, params: {token: IMP.token, sheet: IMP.sheet, ...params}}); Object.assign(IMP, r); drawImport();
}
function drawImport() {
  const m = IMP.mapping, col = sel => `<option value="-1">None</option>` + Array.from({length: IMP.ncols}, (_, i) => `<option value="${i}" ${+sel === i ? 'selected' : ''}>Column ${colName(i)}${IMP.has_header && IMP.header[i] ? ' – ' + esc(IMP.header[i]) : ''}</option>`).join('');
  const cell = (r, i) => (+i >= 0 ? esc(r[+i] ?? '') : '<span class="muted">–</span>');
  const file = `<div class="card"><div class="row spread"><h3 style="margin:0">${esc(IMP.filename)}</h3><span class="muted">${IMP.total} rows found</span></div>
    ${IMP.package ? `<p class="sub">${ic('volume', 16)} Sub Studio package: <b>${IMP.audio}</b> of ${IMP.total} sentences come with their own recording. It is used instead of the computer voice everywhere (practice, Anki, HTML).</p>` : ''}
    <div class="row" style="margin:12px 0">${IMP.sheets.length > 1 ? `<label class="f">Sheet<select data-chg="imp-sheet">${IMP.sheets.map(s => `<option ${s === IMP.sheet ? 'selected' : ''}>${esc(s)}</option>`).join('')}</select></label>` : ''}
      <label class="switch" style="margin-top:20px"><input type="checkbox" data-chg="imp-hdr" ${IMP.has_header ? 'checked' : ''}> First row contains column names</label></div>`;
  const match = `<div class="maprow">${[['norwegian', tName() + ' sentence'], ...(LX.s ? [['english', sName() + ' translation']] : []), ['tags', 'Tags'], ['level', 'Level (1-10)']].map(k => `<label class="f">${k[1]}<select data-chg="imp-map" data-k="${k[0]}" style="width:100%">${col(m[k[0]])}</select></label>`).join('')}</div>`;
  const preview = `<div class="card"><h3>Preview</h3><div class="tblwrap"><table class="tbl"><thead><tr><th>${tName()}</th>${LX.s ? `<th>${sName()}</th>` : ''}<th>Tags</th><th>Level</th></tr></thead><tbody>${IMP.preview.map(r => `<tr><td ${tAttr()}>${cell(r, m.norwegian)}</td>${LX.s ? `<td ${sAttr()}>${cell(r, m.english)}</td>` : ''}<td>${cell(r, m.tags)}</td><td>${cell(r, m.level)}</td></tr>`).join('')}</tbody></table></div></div>`;
  const opts = `<div class="maprow"><label class="f">If a sentence already exists<select data-chg="imp-opt" data-k="dupes" style="width:100%"><option value="skip" ${IMP.dupes === 'skip' ? 'selected' : ''}>Skip it</option><option value="update" ${IMP.dupes === 'update' ? 'selected' : ''}>Update its translation, tags and level</option><option value="allow" ${IMP.dupes === 'allow' ? 'selected' : ''}>Add it again</option></select></label>
      <label class="f">Add a tag to every imported sentence<input class="input" data-chg="imp-opt" data-k="extra" value="${esc(IMP.extra)}" placeholder="for example week-1"></label>
      <label class="f">Level when the file has none<select data-chg="imp-opt" data-k="dlevel" style="width:100%">${[...Array(10)].map((_, i) => `<option ${+IMP.dlevel === i + 1 ? 'selected' : ''}>${i + 1}</option>`).join('')}</select></label></div>`;
  const run = `<div class="row" style="margin-top:16px"><button class="btn primary lg" data-act="commit">${ic('upload', 18)} Import ${IMP.total} rows</button><button class="btn ghost" data-act="goimport">Choose another file</button></div>`;
  putView(cols(fold('i-match', 'Match your columns', match) + fold('i-opts', 'Options', opts), `${file}${run}</div>${preview}`));
}


Object.assign(ACT, {
  commit: async () => {
    const body = {token: IMP.token, sheet: IMP.sheet, has_header: IMP.has_header, mapping: IMP.mapping, duplicates: IMP.dupes, extra_tags: IMP.extra, default_level: +IMP.dlevel};
    const r = await api('import/commit', {method: 'POST', body}); await refreshDbs(); renderShell(); $$('.nav a').forEach(a => a.classList.toggle('on', a.dataset.v === 'import')); $('#ptitle').textContent = 'Import';
    $('#view').innerHTML = `<div class="steps"><div class="card empty"><h3>Import finished</h3><p><b>${r.added}</b> added${r.updated ? `, <b>${r.updated}</b> updated` : ''}${r.skipped ? `, <b>${r.skipped}</b> skipped as duplicates` : ''}${r.empty ? `, ${r.empty} empty rows ignored` : ''}.${r.audio ? ` <b>${r.audio}</b> real recordings saved.` : ''}</p><p class="muted">The database now holds ${r.total} sentences.</p>
      <div class="row" style="justify-content:center"><button class="btn primary" data-act="godash">View dashboard</button><button class="btn" data-act="gopractice">Start practising</button><button class="btn" data-act="golib">Open library</button></div></div></div>`;
  }
});
Object.assign(CHG, {
  'imp-sheet': el => reparse({sheet: el.value}),
  'imp-hdr': el => reparse({has_header: el.checked ? '1' : '0'}),
  'imp-map': el => { IMP.mapping[el.dataset.k] = +el.value; drawImport(); },
  'imp-opt': el => { IMP[el.dataset.k] = el.value; }
});
