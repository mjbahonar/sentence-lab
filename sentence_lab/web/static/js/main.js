'use strict';
/* Start-up.
   Needs: everything else */
(async function boot() {
  applyTheme();
  try { await refreshDbs(); } catch (e) { $('#app').innerHTML = `<div class="card empty" style="margin:40px"><h3>Cannot reach the app</h3><p>${esc(e.message)}</p></div>`; return; }
  renderShell(); route(); resumeAudio(); firstStart();
})();
