'use strict';
/* Shadowing: the microphone and one recording ("take").
   The samples come straight from the microphone (AudioWorklet), so a recording begins exactly when the page says so.
   Opening a microphone takes up to a second and that part used to be lost: "Your turn" is shown only when sound arrives,
   and the microphone stays open MIC_KEEP ms for the next take. Nothing is written to disk.
   Needs: util.js; uses SH, P, shSpeak and shDraw of shadow.js */
const MIC = {now: null, timer: 0};
const MIC_KEEP = 30000, TAKE_MAX = 60000, TAKE_TAIL = 180;                /* ms */
const MIC_NODE = `registerProcessor('lab-mic', class extends AudioWorkletProcessor {
  constructor() { super(); this.b = new Float32Array(1024); this.n = 0; }
  process(inp) {
    const x = inp[0][0];
    if (x) for (let i = 0; i < x.length; i++) { this.b[this.n++] = x[i]; if (this.n === 1024) { this.port.postMessage(this.b.slice()); this.n = 0; } }
    return true;
  }
});`;
const MIC_ERR = {NotAllowedError: 'The browser may not use the microphone. Allow it with the icon in the address bar, then press record again.', NotFoundError: 'No microphone was found. Connect one, then press record again.', NotReadableError: 'Another program is using the microphone. Close it, then press record again.'};
const micCan = () => !!(navigator.mediaDevices?.getUserMedia && window.AudioWorkletNode);

/* Noise suppression and automatic volume of the browser swallow the first sounds, so they are off; a take gets its volume
   afterwards. `echo`: remove the speaker's voice, only for speaking together with it. */
async function micOn(echo) {
  clearTimeout(MIC.timer);
  if (MIC.now?.stream.active && MIC.now.echo === echo) return;
  micOff();
  const mic = {echo, stream: null, ctx: null, on: null};
  try {
    mic.stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: echo, noiseSuppression: false, autoGainControl: false}});
    mic.ctx = new AudioContext();
    const url = URL.createObjectURL(new Blob([MIC_NODE], {type: 'text/javascript'}));
    try { await mic.ctx.audioWorklet.addModule(url); } finally { URL.revokeObjectURL(url); }
    const node = new AudioWorkletNode(mic.ctx, 'lab-mic', {numberOfOutputs: 0, channelCount: 1, channelCountMode: 'explicit'});
    const heard = new Promise(done => { mic.on = x => { if (x.some(v => v !== 0)) done(); }; });
    node.port.onmessage = e => mic.on?.(e.data);
    mic.ctx.createMediaStreamSource(mic.stream).connect(node); mic.ctx.resume();
    await Promise.race([heard, sleep(1500)]);                              /* a muted microphone sends only zeros */
    mic.on = null;
    mic.stream.getTracks().forEach(t => { t.onended = () => { if (MIC.now === mic) { SH.off?.(true); micOff(); } }; });      /* unplugged */
    micOff(); MIC.now = mic;
  } catch (e) { mic.stream?.getTracks().forEach(t => t.stop()); mic.ctx?.close(); throw e; }
}
function micOff() {
  clearTimeout(MIC.timer); const mic = MIC.now; MIC.now = null;
  if (mic) { mic.on = null; mic.stream.getTracks().forEach(t => t.stop()); mic.ctx.close(); }
}
const micLater = () => { clearTimeout(MIC.timer); MIC.timer = setTimeout(() => { if (SH.state === 'idle') micOff(); else micLater(); }, MIC_KEEP); };

/* Record until SH.off(), a silence (`ends`) or the longest time. `say` = ms the speaker needs for the same words, `quiet` = ms of
   silence that end it, `along` = a promise while the speaker is still talking, `voice` = noise alone counts as nothing, `here` = false when the page is gone. Gives a sound for SH.me; null = nothing was heard; undefined = dropped. */
function micTake({ends, auto, say, quiet, along, voice, here = () => !!$('#shadow')}) {
  const mic = MIC.now, rate = mic.ctx.sampleRate, step = Math.round(rate / 100), limit = say * 1.6 + 2500, chunks = [], live = SH.live = [];
  let n = 0, top = 0, peak = 0, floor = 1, loud = 0, last = 0, busy = !!along, tail = 0;
  along?.then(() => { busy = false; last = n / rate * 1000; });
  return new Promise(resolve => {
    const finish = dropped => {
      if (SH.off !== off) return;
      clearTimeout(tail); mic.on = null; SH.off = null; SH.live = null;
      if (dropped) return resolve(undefined);
      const x = new Float32Array(n); let at = 0; chunks.forEach(b => { x.set(b, at); at += b.length; });
      resolve(loud < 3 && (voice || (ends && n / rate * 1000 > limit)) ? null : micLevel(x, rate));
    };
    /* off(): the user is done, sound still on its way is kept; off(true): at once; off(true, true): forget it */
    const off = SH.off = (now, dropped) => { if (now) finish(dropped); else tail = tail || setTimeout(finish, TAKE_TAIL); };
    mic.on = b => {
      if (!here()) { off(true, true); return micOff(); }                /* the page is gone, e.g. another database was opened */
      chunks.push(b);
      for (const v of b) {
        top = Math.max(top, Math.abs(v)); n++; if (n % step) continue;
        live.push(top); peak = Math.max(peak, top); top = 0;
        if (live.length % 5) continue;                                     /* every 50 ms: is that a voice? */
        const ms = live.length * 10, now = Math.max(...live.slice(-5));
        if (ms > 150) floor = Math.min(floor, Math.max(now, .002));
        if (now > Math.max(.008, floor * 3)) { loud++; last = ms; }
        $('#shrec,#say')?.style.setProperty('--lv', Math.min(1, now / Math.max(.05, peak)).toFixed(2));
      }
      const ms = n / rate * 1000; if (busy) last = ms;
      shDrawSoon();
      if (ms > TAKE_MAX || (ends && !busy && ms - last > quiet && (loud >= 3 || ms > limit + 1500)) || (auto && !busy && ms > limit + 4000)) off(true);
    };
  });
}
/* a normal volume, whatever the microphone gives; null = silence */
function micLevel(x, rate) {
  let mean = 0, top = 0; for (const v of x) mean += v; mean /= x.length || 1;
  for (let i = 0; i < x.length; i++) { x[i] -= mean; top = Math.max(top, Math.abs(x[i])); }
  if (top < .004) return null;
  const gain = Math.min(30, .9 / top); for (let i = 0; i < x.length; i++) x[i] *= gain;
  const buf = new AudioBuffer({length: x.length, numberOfChannels: 1, sampleRate: rate}); buf.copyToChannel(x, 0);
  const s = shTrim(buf, .25, .25);                                          /* soft first and last sounds stay */
  return s.silent ? null : s;
}
window.addEventListener('pagehide', micOff);
