"""The self-contained HTML page made by the Anki export: every card in one file, audio included.

__TITLE__, __CSS__ (the Anki card style) and __DATA__ (JSON with cards and audio) are filled in by anki.build_html.
"""

PAGE = r"""<!doctype html>
<html lang="nb">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
__CSS__
html{scroll-behavior:smooth}
.card{padding:0 0 60px}
.bar{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;padding:12px clamp(12px,3vw,28px);
  text-align:left;background:color-mix(in srgb,var(--panel) 82%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.bar h1{margin:0;font-size:18px;font-weight:700;letter-spacing:-.01em}
.bar .sub{font-size:13px;color:var(--muted)}
.grow{flex:1}
.seg{display:inline-flex;padding:3px;gap:2px;border-radius:12px;background:var(--soft);border:1px solid var(--line)}
.seg button,.chip,.btn{font:inherit;font-size:14px;cursor:pointer;border:0;color:var(--muted);background:transparent;border-radius:9px;padding:6px 12px;font-weight:600}
.seg button.on{background:var(--panel);color:var(--ink);box-shadow:0 1px 3px rgba(0,0,0,.12)}
.chip{border:1px solid var(--line);border-radius:99px;padding:5px 12px;display:inline-flex;align-items:center;gap:7px}
.chip i{width:8px;height:8px;border-radius:50%;background:var(--tone)}
.chip.on{color:var(--ink);background:var(--soft);border-color:var(--tone)}
.chip.off{opacity:.55}
.btn{border:1px solid var(--line);background:var(--panel);color:var(--ink)}
.btn:hover,.chip:hover{border-color:var(--muted)}
.btn.primary{background:var(--listen);border-color:var(--listen);color:#fff}
.nightMode .btn.primary{color:#06202f}
.chips{display:flex;flex-wrap:wrap;gap:6px}
main{padding:clamp(16px,4vw,38px) 14px 0}
.progress{max-width:620px;margin:0 auto 16px;display:flex;align-items:center;gap:12px;font-size:13px;color:var(--muted)}
.progress .track{flex:1;height:6px;border-radius:9px;background:var(--line);overflow:hidden}
.progress .track b{display:block;height:100%;background:var(--listen);border-radius:9px;transition:width .3s}
.flip{animation:flip .28s ease}
@keyframes flip{from{opacity:0;transform:translateY(6px) scale(.985)}to{opacity:1;transform:none}}
.controls{max-width:620px;margin:18px auto 0;display:flex;gap:10px;justify-content:center}
.controls .btn{flex:1;max-width:220px;padding:13px 16px;font-size:16px;border-radius:14px}
.controls .again{color:var(--bad);border-color:color-mix(in srgb,var(--bad) 40%,var(--line))}
.controls .good{color:var(--good);border-color:color-mix(in srgb,var(--good) 40%,var(--line))}
kbd{font:600 11px ui-monospace,monospace;padding:1px 6px;border-radius:5px;border:1px solid var(--line);color:var(--muted);margin-left:6px}
.done{max-width:520px;margin:0 auto;text-align:center}
.done .big{font-size:54px;font-weight:700;margin:14px 0 4px}
.grid{display:grid;gap:16px;max-width:1240px;margin:0 auto}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;break-inside:avoid}
.pair .nt{padding:22px 18px 18px;border-radius:22px;max-width:none}
.pair .no{font-size:23px;margin-top:16px}.pair .en.big{font-size:21px}
.pair .stage .replay-button svg{width:64px;height:64px}
.side{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.1em;margin:0 0 6px 6px;text-align:left}
.search{font:inherit;font-size:14px;padding:7px 12px;border-radius:10px;border:1px solid var(--line);background:var(--panel);color:var(--ink);min-width:180px}
.empty{color:var(--muted);padding:40px}
.embed{min-height:0!important;padding-bottom:0}
.embed .bar{display:none}
.embed main{padding:10px 8px}
.embed .grid{gap:12px}
@media (max-width:540px){.pair{grid-template-columns:1fr}}
@media print{.bar,.controls,.progress{display:none!important} .card{background:#fff} .pair{page-break-inside:avoid} .nt{box-shadow:none}}
</style>
</head>
<body class="card">
<div class="bar">
  <div><h1 id="title"></h1><div class="sub" id="sub"></div></div>
  <div class="grow"></div>
  <div class="seg" id="mode"><button data-m="study" class="on">Study</button><button data-m="browse">All cards</button></div>
  <div class="chips" id="types"></div>
  <input class="search" id="q" type="search" placeholder="Search" hidden>
  <button class="btn" id="shuffle" title="Shuffle (S)">Shuffle</button>
  <button class="btn" id="theme" title="Light / dark (T)">Auto</button>
  <button class="btn" id="print" title="Print all cards" hidden>Print</button>
</div>
<main id="main"></main>
<script type="application/json" id="data">__DATA__</script>
<script>
'use strict';
const D = JSON.parse(document.getElementById('data').textContent);
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const store = {get: (k, d) => { try { const v = localStorage.getItem('ntdeck-' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set: (k, v) => { try { localStorage.setItem('ntdeck-' + k, JSON.stringify(v)); } catch (e) {} }};
const COLORS = {listen: 'var(--listen)', translate: 'var(--translate)', dictation: 'var(--dictation)', read: 'var(--read)'};
let mode = D.embed ? 'browse' : 'study', theme = store.get('theme', 'auto'), on = new Set(D.types.map(t => t[0])), query = '';
let order = D.cards.map((_, i) => i), queue = [], pos = 0, shown = false, typed = '', stats = {good: 0, again: 0};

/* ---------- audio ---------- */
let player = null;
function playKeys(keys) {
  if (player) player.pause();
  let i = 0;
  const next = () => { if (i >= keys.length) return; const src = D.audio[keys[i++]]; if (!src) return next(); player = new Audio(src); player.onended = next; player.play().catch(() => {}); };
  next();
}
const keysIn = el => [...el.querySelectorAll('[data-a]')].map(a => a.dataset.a);
document.addEventListener('click', e => { const a = e.target.closest('[data-a]'); if (a) { e.preventDefault(); playKeys([a.dataset.a]); } });

/* ---------- typing comparison (like Anki) ---------- */
function compare(typed, exp) {
  if (!typed.trim()) return esc(exp);
  const a = [...typed], b = [...exp], n = a.length, m = b.length, eq = (x, y) => x.toLowerCase() === y.toLowerCase();
  const L = Array.from({length: n + 1}, () => new Int16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = eq(a[i], b[j]) ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = [], push = (c, ch) => { const l = out[out.length - 1]; if (l && l[0] === c) l[1] += ch; else out.push([c, ch]); };
  let i = 0, j = 0;
  while (i < n && j < m) { if (eq(a[i], b[j])) { push('typeGood', b[j]); i++; j++; } else if (L[i + 1][j] >= L[i][j + 1]) push('typeBad', a[i++]); else push('typeMissed', b[j++]); }
  while (i < n) push('typeBad', a[i++]);
  while (j < m) push('typeMissed', b[j++]);
  return out.map(([c, t]) => `<span class="${c}">${esc(t)}</span>`).join('');
}
function fillTyping(el, text) { el.querySelectorAll('code.typeans').forEach(c => c.innerHTML = compare(text, c.dataset.exp)); }

/* ---------- views ---------- */
const visible = () => order.filter(i => on.has(D.cards[i].t) && (!query || D.cards[i].q.toLowerCase().includes(query)));
function restart(list) { queue = list || visible(); pos = 0; shown = false; stats = {good: 0, again: 0}; render(); }
function render() {
  const m = $('#main');
  document.body.classList.toggle('embed', !!D.embed);
  $('#q').hidden = $('#print').hidden = mode !== 'browse';
  $('#shuffle').hidden = false;
  if (mode === 'browse') {
    const list = visible();
    m.innerHTML = list.length ? `<div class="grid">${list.map(i => { const c = D.cards[i]; return `<div class="pair"><div><p class="side">Front</p>${c.f}</div><div><p class="side">Back</p>${c.b}</div></div>`; }).join('')}</div>` : '<p class="empty">No cards match.</p>';
    m.querySelectorAll('input.typeans').forEach(x => x.disabled = true);
    fillTyping(m, '');
    return;
  }
  if (!queue.length) { m.innerHTML = '<p class="empty">No cards. Turn on a card type above.</p>'; return; }
  if (pos >= queue.length) {
    const total = stats.good + stats.again;
    m.innerHTML = `<div class="nt done flip"><div class="kind"><i></i>Finished</div><div class="big">${total ? Math.round(100 * stats.good / total) : 0}%</div>
      <p class="prompt">${stats.good} good · ${stats.again} again</p><div class="controls"><button class="btn" id="re">Start again</button><button class="btn primary" id="sh">Shuffle and start</button></div></div>`;
    $('#re').onclick = () => restart(); $('#sh').onclick = () => { shuffle(); restart(); };
    return;
  }
  const c = D.cards[queue[pos]], left = queue.length - pos;
  m.innerHTML = `<div class="progress"><span>${pos + 1} / ${queue.length}</span><div class="track"><b style="width:${100 * pos / queue.length}%"></b></div><span>${left} left</span></div>
    <div class="flip" id="face">${shown ? c.b : c.f}</div>
    <div class="controls">${shown ? '<button class="btn again" id="again">Again<kbd>1</kbd></button><button class="btn good" id="good">Good<kbd>2</kbd></button>' : '<button class="btn primary" id="show">Show answer<kbd>Space</kbd></button>'}</div>`;
  const face = $('#face');
  if (shown) { fillTyping(face, typed); $('#again').onclick = () => answer(false); $('#good').onclick = () => answer(true); }
  else { $('#show').onclick = reveal; const inp = face.querySelector('input.typeans'); if (inp) { inp.focus(); inp.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); reveal(); } }); } }
  playKeys(keysIn(face));
}
function reveal() { const inp = document.querySelector('#face input.typeans'); typed = inp ? inp.value : ''; shown = true; render(); }
function answer(good) {
  if (good) stats.good++; else { stats.again++; queue.splice(Math.min(queue.length, pos + 4), 0, queue[pos]); }
  pos++; shown = false; typed = ''; render();
}
function shuffle() { for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; } }
function applyTheme() {
  const dark = theme === 'dark' || (theme === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.body.classList.toggle('nightMode', dark); document.body.classList.toggle('night_mode', dark);
  $('#theme').textContent = {auto: 'Auto theme', light: 'Light', dark: 'Dark'}[theme];
}
function drawTypes() {
  $('#types').innerHTML = D.types.length > 1 ? D.types.map(([k, label]) => `<button class="chip ${on.has(k) ? 'on' : 'off'}" data-t="${k}" style="--tone:${COLORS[k]}"><i></i>${label}</button>`).join('') : '';
}

/* ---------- controls ---------- */
$('#title').textContent = D.name;
$('#sub').textContent = `${D.cards.length} cards · ${D.sentences} sentences · ${D.made}`;
document.title = D.name;
$('#mode').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; mode = b.dataset.m; $('#mode').querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); mode === 'study' ? restart() : render(); });
$('#types').addEventListener('click', e => { const b = e.target.closest('[data-t]'); if (!b) return; const k = b.dataset.t; if (on.has(k) && on.size > 1) on.delete(k); else on.add(k); drawTypes(); mode === 'study' ? restart() : render(); });
$('#q').addEventListener('input', e => { query = e.target.value.trim().toLowerCase(); render(); });
$('#shuffle').onclick = () => { shuffle(); mode === 'study' ? restart() : render(); };
$('#theme').onclick = () => { theme = {auto: 'light', light: 'dark', dark: 'auto'}[theme]; store.set('theme', theme); applyTheme(); };
$('#print').onclick = () => print();
matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', applyTheme);
document.addEventListener('keydown', e => {
  if (e.target.matches('input,textarea') || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === 's') return $('#shuffle').click();
  if (k === 't') return $('#theme').click();
  if (mode !== 'study') return;
  if ((k === ' ' || k === 'enter') && pos < queue.length) { e.preventDefault(); shown ? answer(true) : reveal(); }
  else if (k === '1' && shown) answer(false);
  else if (k === '2' && shown) answer(true);
  else if (k === 'r') { const f = $('#face'); if (f) playKeys(keysIn(f)); }
});
if (D.embed) { mode = 'browse'; theme = D.theme || 'auto'; }
applyTheme(); drawTypes(); restart();
</script>
</body>
</html>
"""
