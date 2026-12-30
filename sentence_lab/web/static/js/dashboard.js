'use strict';
/* Dashboard view: progress, charts, audio generation.
   Needs: shell.js */
function barChart(daily) {
  const W = matchMedia('(max-width:640px)').matches ? 340 : 470, H = 180, pad = 14, bw = W < 400 ? 6 : 9, gap = (W - pad * 2 - bw * daily.length) / (daily.length - 1), max = Math.max(5, ...daily.map(d => d.correct + d.wrong)), base = H - 26, sc = (H - 44) / max;
  const bars = daily.map((d, i) => { const x = pad + i * (bw + gap), hc = d.correct * sc, hw = d.wrong * sc;
    return `<rect x="${x}" y="${base - hc}" width="${bw}" height="${hc}" rx="3" fill="var(--ch-ok)"/><rect x="${x}" y="${base - hc - hw - (hc && hw ? 1 : 0)}" width="${bw}" height="${hw}" rx="3" fill="var(--ch-bad)"/>
    <rect x="${x - 3}" y="10" width="${bw + 6}" height="${H - 36}" fill="transparent"><title>${d.date}: ${d.correct} right, ${d.wrong} wrong</title></rect>
    ${i % 5 === 0 || i === daily.length - 1 ? `<text x="${x + bw / 2}" y="${H - 8}" font-size="13" text-anchor="middle" fill="var(--muted)">${d.date.slice(5).replace('-', '/')}</text>` : ''}`; }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Answers per day, last 30 days"><line x1="${pad}" x2="${W - pad}" y1="${base + 1}" y2="${base + 1}" stroke="var(--line)"/>${bars}</svg>`;
}
function donut(parts) {
  const R = 54, C = 2 * Math.PI * R, tot = parts.reduce((a, p) => a + p.v, 0) || 1; let off = 0;
  return `<svg viewBox="0 0 140 140" width="150" height="150"><circle r="${R}" cx="70" cy="70" fill="none" stroke="var(--line)" stroke-width="16"/>${parts.map(p => { const len = C * p.v / tot, s = `<circle r="${R}" cx="70" cy="70" fill="none" stroke="${p.c}" stroke-width="16" stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"><title>${p.l}: ${p.v}</title></circle>`; off += len; return s; }).join('')}</svg>`;
}
async function vDashboard() {
  const here = onPage('dashboard'), d = await api('stats'); if (!here()) return;
  const h = new Date().getHours(), greet = LX.t === 'no' ? (h < 10 ? 'God morgen' : h < 15 ? 'God dag' : h < 18 ? 'God ettermiddag' : 'God kveld') : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
  if (!d.total) {
    $('#view').innerHTML = `<div class="card empty"><div>${logo(52)}</div><h3>${greet}! This database is empty</h3><p class="muted">Import a file with ${tName()} sentences, or write them yourself in the Library.</p><button class="btn primary lg" data-act="goimport">${ic('upload')} Import sentences</button> <button class="btn lg" data-act="golib">Open the Library</button></div>`; return;
  }
  const goalPct = Math.min(100, pct(d.today, P.goal));
  const msg = d.due ? `${d.due} sentence${d.due > 1 ? 's are' : ' is'} ready for review and ${d.new} still new.` : `${d.new} sentence${d.new === 1 ? ' is' : 's are'} still new. Nothing is due right now.`;
  const lvRows = d.by_level.map(l => `<tr><td>${lvPill(l.level)}</td><td>${l.practiced}/${l.total}</td><td style="width:45%"><div class="bar"><i style="width:${pct(l.ok, l.att)}%;background:${lvColor(l.level)}"></i></div></td><td>${l.att ? pct(l.ok, l.att) + '%' : '–'}</td></tr>`).join('');
  const tagRows = d.tags.slice(0, 12).map(t => `<tr><td><span class="chip">${esc(t.tag)}</span></td><td>${t.mastered}/${t.total}</td><td style="width:34%"><div class="bar ok"><i style="width:${pct(t.ok, t.att)}%"></i></div></td><td>${t.att ? pct(t.ok, t.att) + '%' : '–'}</td><td><button class="btn sm ghost" data-act="tagpractice" data-tag="${esc(t.tag)}">Practise</button></td></tr>`).join('');
  const modeNames = Object.fromEntries(MODE_KEYS.map(k => [k, MODES[k].name]));
  const goal = `<div class="goal"><span>Today</span><b>${d.today} <span style="font-size:18px;font-weight:400">of ${P.goal} answers</span></b><div class="bar"><i style="width:${goalPct}%"></i></div><span>${d.today ? pct(d.today_correct, d.today) + '% correct today' : 'No answers yet today'}</span></div>`;
  const hero = `<section class="card hero"><div><h2>${greet}!</h2><p>${msg}${d.streak ? ` You are on a ${d.streak}-day streak.` : ''}</p>
    <div class="row"><button class="btn primary lg" data-act="quick" data-s="smart">${ic('play', 18)} Start practising</button>${d.due ? `<button class="btn lg" data-act="quick" data-s="due">Review ${d.due} due</button>` : ''}${d.missed ? `<button class="btn lg" data-act="quick" data-s="missed">Redo ${d.missed} missed</button>` : ''}</div></div></section>`;
  const stats = `<section class="stats">
    <div class="stat">${ic('database')}<b>${d.total}</b><span>sentences, ${d.practiced} practised</span></div>
    <div class="stat">${ic('target')}<b>${d.attempts ? pct(d.correct, d.attempts) + '%' : '–'}</b><span>accuracy over ${d.attempts} answers</span></div>
    <div class="stat">${ic('flame')}<b>${d.streak}</b><span>day streak</span></div>
    <div class="stat">${ic('clock')}<b>${Math.round(d.minutes)}</b><span>minutes practised</span></div>
    <div class="stat">${ic('rotate')}<b>${d.due}</b><span>due for review</span></div>
    <div class="stat">${ic('check')}<b>${d.mastered}</b><span>mastered (box 5 or higher)</span></div></section>`;
  const charts = `<section class="grid2">
    <div class="card"><h3>Answers in the last 30 days</h3>${barChart(d.daily)}<div class="legend"><span><i style="background:var(--ch-ok)"></i>Right</span><span><i style="background:var(--ch-bad)"></i>Wrong</span></div></div>
    <div class="card"><h3>Your progress</h3><div class="row" style="gap:24px;flex-wrap:nowrap">${donut([{l: 'Mastered', v: d.mastered, c: 'var(--ch-ok)'}, {l: 'Learning', v: d.learning, c: 'var(--ch-mid)'}, {l: 'New', v: d.new, c: 'var(--ch-new)'}])}
      <div class="feed" style="flex:1">${[['Mastered', d.mastered, 'var(--ch-ok)'], ['Learning', d.learning, 'var(--ch-mid)'], ['New', d.new, 'var(--ch-new)']].map(x => `<div class="it"><span class="dot" style="background:${x[2]}"></span><span style="flex:1">${x[0]}</span><b>${x[1]}</b></div>`).join('')}</div></div>
      </div></section>`;
  const level = `<table class="tbl"><tbody>${lvRows}</tbody></table>`;
  const modeRows = d.by_mode.filter(m => modeNames[m.mode]).sort((a, b) => b.n - a.n).map(m => `<tr><td>${modeNames[m.mode]}</td><td style="width:34%"><div class="bar ok"><i style="width:${pct(m.ok, m.n)}%"></i></div></td><td>${pct(m.ok, m.n)}%</td><td class="muted">${m.n} answer${m.n === 1 ? '' : 's'}</td></tr>`).join('');
  const byMode = modeRows ? `<section class="card"><h3>By exercise</h3><table class="tbl bymode"><tbody>${modeRows}</tbody></table></section>` : '';
  const topic = `<div class="card"><h3>By topic</h3>${tagRows ? `<table class="tbl"><tbody>${tagRows}</tbody></table>` : '<p class="muted">Add tags to your sentences to see topics here.</p>'}</div>`;
  const hardest = `<div class="card"><h3>Hardest sentences</h3>${d.hardest.length ? `<div class="feed">${d.hardest.map(r => `<div class="it"><button class="icon-btn sm" data-play="${esc(r.norwegian)}" data-lang="${LX.t}" title="Play" aria-label="Play">${ic('volume', 16)}</button><div style="flex:1"><b ${tAttr()}>${esc(r.norwegian)}</b><div class="muted" ${sAttr()}>${esc(trOf(r))}</div></div><span class="pill due">${r.accuracy}%</span></div>`).join('')}</div>` : '<p class="muted">Nothing difficult yet. Sentences you often miss will appear here.</p>'}</div>`;
  const recent = `${d.recent.length ? `<div class="feed">${d.recent.map(r => `<div class="it"><span class="dot ${r.correct ? 'y' : 'n'}">${ic(r.correct ? 'check' : 'x', 13)}</span><span style="flex:1" ${tAttr()}>${esc(r.norwegian)}</span><span class="muted">${ago(r.ts)}</span></div>`).join('')}</div>` : '<p class="muted">Your answers will show up here.</p>'}`;
  const audio = `<p class="sub">Sentences are turned into speech with a free text-to-speech service the first time you play them and then saved in the database. Make them in advance to practise smoothly.</p>
    <div class="row spread"><div>${LX.codes.map((l, i) => `<b>${d.audio[l]}</b>${i ? '' : ` of ${d.total}`} ${LX.name(l)}`).join(' · ')} ready</div>
    <div class="row"><button class="btn" data-act="audall">${ic('volume', 16)} Make audio…</button></div></div>`;
  $('#view').innerHTML = cols(fold('d-today', 'Daily goal', goal) + fold('d-level', 'By level', level) + fold('d-recent', 'Recent answers', recent) + fold('d-audio', 'Audio', audio, {open: false}),
      `${hero}${stats}${charts}${byMode}<section class="grid2">${topic}${hardest}</section>`);
}

Object.assign(ACT, {
  quick: async b => { const q = await api('practice/queue', {method: 'POST', body: {strategy: b.dataset.s, count: P.cfg.count || 0}}); if (!q.rows.length) return toast('Nothing to practise here yet.', 'bad'); beginSession(q.rows); },
  tagpractice: b => { P.cfg.tags = [b.dataset.tag]; P.cfg.strategy = 'random'; savePrefs(); SES = null; go('practice'); },
});
