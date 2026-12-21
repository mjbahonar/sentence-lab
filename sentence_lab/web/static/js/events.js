'use strict';
/* One delegated listener per event type; views register handlers in ACT / CHG / INP.
   Needs: util.js, audio.js, ui.js */

document.addEventListener('click', e => {
  const p = e.target.closest('[data-play]');
  if (p) { e.preventDefault(); AU.play(p.dataset.play, p.dataset.lang, p); return; }
  const b = e.target.closest('[data-act]');
  if (!b || !ACT[b.dataset.act]) return;
  e.preventDefault();
  Promise.resolve(ACT[b.dataset.act](b, e)).catch(err => toast(err.message, 'bad'));
});
document.addEventListener('change', e => {
  const el = e.target.closest('[data-chg]');
  if (el && CHG[el.dataset.chg]) Promise.resolve(CHG[el.dataset.chg](el)).catch(err => toast(err.message, 'bad'));
});
const inpTimers = {};   /* one timer per field, so typing in one field is never lost by input in another */
document.addEventListener('input', e => {
  const k = e.target.dataset && e.target.dataset.inp;
  if (!k || !INP[k]) return;
  clearTimeout(inpTimers[k]); inpTimers[k] = setTimeout(() => INP[k](e.target), 250);
});
window.addEventListener('hashchange', route);
