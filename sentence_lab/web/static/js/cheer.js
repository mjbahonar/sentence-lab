'use strict';
/* A small burst of paper confetti for an answer that is exactly right, in every mode that checks it. Called by reveal() in practice_session.js.
   Colours come from the theme. Nothing moves when the computer asks for less motion. */
const CHEER = {ms: 1500, n: 44, colours: ['--ch-ok', '--ch-mid', '--ch-one', '--ch-bad', '--fjord']};
function cheer(from) {
  if (!from || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  $('#cheer')?.remove();
  const css = getComputedStyle(document.documentElement), colours = CHEER.colours.map(v => css.getPropertyValue(v).trim()).filter(Boolean);
  const c = document.createElement('canvas'), dpr = window.devicePixelRatio || 1, w = innerWidth, h = innerHeight, g = c.getContext('2d');
  c.id = 'cheer'; c.setAttribute('aria-hidden', 'true'); c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:40';
  c.width = w * dpr; c.height = h * dpr; document.body.append(c);
  const r = from.getBoundingClientRect(), y0 = Math.min(Math.max(r.top, 0), h), rnd = (a, b) => a + Math.random() * (b - a);
  /* two poppers on the upper corners of the answer, each aimed up and a little inwards */
  const bits = Array.from({length: CHEER.n}, (_, i) => {
    const side = i % 2 ? 1 : -1, angle = rnd(-.2, .9) * -side, speed = rnd(420, 980);
    return {x: r.left + r.width / 2 + side * (r.width / 2 - 10), vx: Math.sin(angle) * speed, vy: -Math.cos(angle) * speed, wide: rnd(5, 8), long: rnd(8, 14), round: i % 5 === 0,
      turn: rnd(0, 6.3), spin: rnd(-5, 5), flip: rnd(0, 6.3), flap: rnd(7, 13), sway: rnd(4, 14), col: colours[i % colours.length], late: rnd(0, .08)};
  });
  let t0 = 0;
  const draw = now => {
    t0 = t0 || now; const t = (now - t0) / 1000, end = CHEER.ms / 1000;
    if (t >= end || !from.isConnected || !from.offsetParent) return c.remove();            /* over, or the next card is there */
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
    for (const b of bits) {
      const s = t - b.late; if (s < 0) continue;
      const drag = (1 - Math.exp(-3.6 * s)) / 3.6;                                        /* paper: fast at first, then it floats down */
      const x = b.x + b.vx * drag + Math.sin(s * 4 + b.flip) * b.sway * Math.min(1, s * 2), y = y0 + b.vy * drag + 150 * s * s;
      g.save(); g.globalAlpha = Math.min(1, (end - t) / .5); g.translate(x, y); g.rotate(b.turn + b.spin * s); g.scale(1, Math.cos(b.flip + b.flap * s));
      g.fillStyle = b.col; g.beginPath();
      if (b.round) g.arc(0, 0, b.wide / 2, 0, 7); else g.rect(-b.wide / 2, -b.long / 2, b.wide, b.long);
      g.fill(); g.restore();
    }
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
}
