import { Bolt } from './sphero.js';
import { findBlob, rgbToHsv } from './vision.js';
import { Round, LOCK_RADIUS } from './scoring.js';

const $ = id => document.getElementById(id);
const view = $('view'), ctx = view.getContext('2d');
const small = document.createElement('canvas');
small.width = 320; small.height = 180;
const sctx = small.getContext('2d', { willReadFrequently: true });
const BOARD_KEY = 'sphero_tracker_leaderboard';

let source = null;          // <video> or <img> currently feeding the canvas
let hue = 300, blob = null, round = null, countdown = 0, lastResult = null;
let boltHeading = 0, autoUntil = 0, autoSpeed = 0, lastDrive = 0, wasDriving = false;
let droneStatus = null, lastRc = 0, rcBusy = false;
const keys = new Set();
const buttonsBefore = new Map();

const say = text => { $('message').textContent = text; };
const colour = () => $('colour').value.split(',').map(Number);

const bolt = new Bolt(() => {
  $('boltStatus').textContent = 'BOLT disconnected.';
  $('boltConnect').disabled = false; $('boltOff').disabled = true;
});

// ---------------------------------------------------------------- video sources
function stopSource() {
  if (source?.srcObject) source.srcObject.getTracks().forEach(t => t.stop());
  if (source === $('mjpeg')) source.removeAttribute('src');
  source = null; blob = null;
}

async function useStream(getStream) {
  try {
    const stream = await getStream();
    stopSource();
    const video = document.createElement('video');
    video.muted = true; video.playsInline = true; video.srcObject = stream;
    await video.play();
    source = video;
    say('Video on. Click the BOLT in the picture to set its colour, then start a round.');
  } catch (err) {
    say(`Could not open video: ${err.message}`);
  }
}

async function useCamera(deviceId) {
  await useStream(() => navigator.mediaDevices.getUserMedia({
    video: deviceId ? { deviceId: { exact: deviceId } } : { width: 1280, height: 720 } }));
  const cams = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
  $('cameras').replaceChildren(...cams.map((c, i) => new Option(c.label || `Camera ${i + 1}`, c.deviceId)));
  if (deviceId) $('cameras').value = deviceId;
  $('cameras').hidden = cams.length < 2;
}

function useTello() {
  stopSource();
  $('mjpeg').src = `/video?${Date.now()}`;
  source = $('mjpeg');
  say('Waiting for Tello video. Click the BOLT in the picture to set its colour.');
}

$('srcCamera').onclick = () => useCamera();
$('cameras').onchange = e => useCamera(e.target.value);
$('srcScreen').onclick = () => {
  if (!navigator.mediaDevices?.getDisplayMedia) return say('Screen capture is not available in this browser.');
  useStream(() => navigator.mediaDevices.getDisplayMedia({ video: true }));
};
$('srcTello').onclick = useTello;

// ---------------------------------------------------------------- Pi bridge
async function post(path, body) {
  const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bridge': '1' }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`Bridge error ${res.status}`);
  return res.json();
}

async function droneCommand(cmd) {
  if (!droneStatus) return;
  try {
    const out = await post('/api/cmd', { cmd });
    if (!out.ok) say(out.message);
  } catch (err) { say(`Lost the Pi bridge: ${err.message}`); }
}

function showDrone(s) {
  droneStatus = s;
  $('droneStatus').textContent = `${s.simulate ? 'PRACTICE MODE. ' : ''}${s.connected ? 'Connected' : 'Not connected'}`
    + ` | battery ${s.battery ?? '?'}% | height ${s.height} cm | ${s.airborne ? 'FLYING' : 'landed'}`;
}

async function findBridge() {
  try {
    const res = await fetch('/api/status');
    const s = await res.json();
    if (!s.bridge) return;
    $('dronePanel').hidden = false; $('srcTello').hidden = false;
    showDrone(s); useTello();
  } catch { /* plain static hosting: no drone bridge here */ }
}

document.querySelectorAll('[data-cmd]').forEach(b => { b.onclick = () => droneCommand(b.dataset.cmd); });

// ---------------------------------------------------------------- input
const dead = v => Math.abs(v) < 0.15 ? 0 : v;

function pads() { return [...(navigator.getGamepads?.() ?? [])].filter(Boolean); }

function refreshPads() {
  for (const [id, none] of [['pilotPad', 'Keyboard only'], ['boltPad', 'I J K L keys']]) {
    const sel = $(id), was = sel.value;
    sel.replaceChildren(new Option(none, ''), ...pads().map(p => new Option(`${p.index + 1}: ${p.id.slice(0, 28)}`, p.index)));
    if ([...sel.options].some(o => o.value === was)) sel.value = was;
    if (id === 'pilotPad' && sel.value === '' && pads().length) sel.value = String(pads()[0].index);
  }
}
addEventListener('gamepadconnected', refreshPads);
addEventListener('gamepaddisconnected', refreshPads);

const padFor = id => $(id).value === '' ? null : pads().find(p => p.index === Number($(id).value)) ?? null;
const pair = (plus, minus) => (keys.has(plus) ? 1 : 0) - (keys.has(minus) ? 1 : 0);

function panic() {
  if ($('boltMode').value === 'auto') $('boltMode').value = 'none';
  bolt.stop(boltHeading);
  keys.clear();
  if (droneStatus) post('/api/rc', { a: 0, b: 0, c: 0, d: 0 }).catch(() => {});
  say('Stopped. Drone hovering (L to land). If the BOLT was on Auto, select Auto again to resume.');
}

addEventListener('keydown', e => {
  if (e.target.matches('select, input') && e.code !== 'Space') return;
  if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Enter'].includes(e.code)) e.preventDefault();
  if (!e.repeat) {
    if (e.code === 'Space') return panic();
    if (e.code === 'Enter') return toggleRound();
    if (e.code === 'KeyT') droneCommand('takeoff');
    if (e.code === 'KeyL') droneCommand('land');
  }
  keys.add(e.code);
});
addEventListener('keyup', e => keys.delete(e.code));
addEventListener('blur', () => keys.clear());

function padButtons() {
  const pad = padFor('pilotPad');
  if (!pad) return;
  const now = pad.buttons.map(b => b.pressed);
  const before = buttonsBefore.get(pad.index) ?? [];
  const hit = i => now[i] && !before[i];
  if (hit(9)) droneCommand(droneStatus?.airborne ? 'land' : 'takeoff');
  if (hit(1)) droneCommand('land');
  if (hit(3)) toggleRound();
  if (now[4] && now[5] && !(before[4] && before[5])) droneCommand('emergency');
  buttonsBefore.set(pad.index, now);
}

async function flyDrone(t) {
  if (!droneStatus || rcBusy || t - lastRc < 80) return;
  lastRc = t; rcBusy = true;
  const pad = padFor('pilotPad'), k = Number($('droneSpeed').value);
  const mix = (axis, plus, minus, sign = 1) =>
    Math.round(k * Math.max(-1, Math.min(1, pair(plus, minus) + sign * dead(pad?.axes[axis] ?? 0))));
  try {
    showDrone(await post('/api/rc', {
      a: mix(2, 'ArrowRight', 'ArrowLeft'), b: mix(3, 'ArrowUp', 'ArrowDown', -1),
      c: mix(1, 'KeyW', 'KeyS', -1), d: mix(0, 'KeyD', 'KeyA'),
    }));
  } catch {
    $('droneStatus').textContent = 'Lost the Pi bridge. Is bridge.py still running?';
  } finally { rcBusy = false; }
}

// ---------------------------------------------------------------- Sphero
$('boltConnect').onclick = async () => {
  $('boltStatus').textContent = 'Connecting...';
  try {
    await bolt.connect();
    await bolt.setColour(colour());
    $('boltStatus').textContent = `Connected to ${bolt.name}.`;
    $('boltConnect').disabled = true; $('boltOff').disabled = false;
  } catch (err) {
    $('boltStatus').textContent = err.message;
  }
};
$('boltOff').onclick = () => bolt.disconnect();
$('aim').onclick = () => { boltHeading = (boltHeading + 30) % 360; bolt.aimLight(); bolt.stop(boltHeading); };
$('aimSet').onclick = async () => { await bolt.resetHeading(); boltHeading = 0; await bolt.setColour(colour()); };
$('boltMode').onchange = () => bolt.stop(boltHeading);
$('colour').onchange = () => { hue = rgbToHsv(...colour())[0]; bolt.setColour(colour()); };

const LEVELS = { easy: [2.0, 3.0, 45, 0.15], medium: [1.2, 2.2, 75, 0.1], hard: [0.6, 1.4, 120, 0.2] };

function driveBolt(t) {
  if (!bolt.connected || t - lastDrive < 150) return;
  const mode = $('boltMode').value, max = Number($('boltSpeed').value);
  let speed = null;
  if (mode === 'manual') {
    const pad = padFor('boltPad');
    const x = pad ? dead(pad.axes[0]) : pair('KeyL', 'KeyJ');
    const y = pad ? dead(pad.axes[1]) : pair('KeyK', 'KeyI');
    speed = Math.min(1, Math.hypot(x, y)) * max;
    if (speed) boltHeading = (Math.atan2(x, -y) * 180 / Math.PI + 360) % 360;
  } else if (mode === 'auto' && round && countdown <= 0) {
    const [lo, hi, turn, pause] = LEVELS[$('difficulty').value];
    if (t > autoUntil) {
      // Mostly doubles back, which keeps the robot in roughly the same area.
      boltHeading = (boltHeading + 180 + (Math.random() * 2 - 1) * turn + 360) % 360;
      autoSpeed = Math.random() < pause ? 0 : max * (0.7 + Math.random() * 0.3);
      autoUntil = t + 1000 * (lo + Math.random() * (hi - lo));
    }
    speed = autoSpeed;
  }
  lastDrive = t;
  // Resend while moving (commands expire); send one stop when we finish.
  if (speed) { bolt.drive(speed, boltHeading); wasDriving = true; }
  else if (wasDriving) { bolt.stop(boltHeading); wasDriving = false; }
}

// ---------------------------------------------------------------- round
function toggleRound() {
  if (round) return endRound(false);
  if (!source) return say('Choose a video source first.');
  round = new Round(Number($('length').value));
  countdown = 3; autoUntil = 0;
  $('start').textContent = 'Abort round (Enter)';
  say('Get ready...');
}

function loadBoard() {
  try { const v = JSON.parse(localStorage.getItem(BOARD_KEY)); return Array.isArray(v) ? v : []; }
  catch { return []; }
}

function showBoard() {
  const rows = loadBoard();
  $('board').replaceChildren(...(rows.length ? rows : [null]).map(r => {
    const li = document.createElement('li');
    li.textContent = r ? `${r.score} pts, ${r.accuracy}% accuracy, ${r.seconds}s (${r.grade})` : 'No rounds yet';
    return li;
  }));
}

function endRound(completed) {
  const finished = round;
  round = null;
  bolt.stop(boltHeading); wasDriving = false;
  $('start').textContent = 'Start round (Enter)';
  if (!completed) return say('Round aborted.');
  const s = finished.summary();
  lastResult = finished;
  $('csv').disabled = false;
  const board = [...loadBoard(), { ...s, seconds: finished.seconds }].sort((a, b) => b.score - a.score).slice(0, 8);
  try { localStorage.setItem(BOARD_KEY, JSON.stringify(board)); } catch { /* private browsing */ }
  showBoard();
  say(`Grade ${s.grade}: ${s.score} points. Accuracy ${s.accuracy}%, in view ${s.visible}%, locked ${s.locked}%, best lock ${s.bestLock}s.`);
}

$('start').onclick = e => { e.target.blur(); toggleRound(); };
$('panic').onclick = e => { e.target.blur(); panic(); };
$('csv').onclick = () => {
  const lines = ['time_s,target_seen,offset,score', ...lastResult.samples.map(p =>
    `${p.t.toFixed(2)},${p.seen ? 1 : 0},${p.offset === null ? '' : p.offset.toFixed(3)},${Math.round(p.score)}`)];
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' }));
  a.download = 'tracking-round.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

// Click the video to sample the BOLT's colour as the camera actually sees it.
view.onclick = e => {
  if (!source) return;
  const r = view.getBoundingClientRect();
  const x = Math.floor((e.clientX - r.left) / r.width * 320), y = Math.floor((e.clientY - r.top) / r.height * 180);
  const d = sctx.getImageData(Math.max(0, x - 3), Math.max(0, y - 3), 7, 7).data;
  let sx = 0, sy = 0, n = 0;
  for (let i = 0; i < d.length; i += 4) {
    const [h, s, v] = rgbToHsv(d[i], d[i + 1], d[i + 2]);
    if (s > 0.3 && v > 0.25) { sx += Math.cos(h * Math.PI / 180); sy += Math.sin(h * Math.PI / 180); n++; }
  }
  if (!n) return say('That spot has too little colour. Click the glowing edge of the BOLT.');
  hue = (Math.atan2(sy, sx) * 180 / Math.PI + 360) % 360;
  say(`Colour set (hue ${Math.round(hue)}°).`);
};

// ---------------------------------------------------------------- main loop
function drawFrame() {
  const w = source?.videoWidth || source?.naturalWidth;
  const h = source?.videoHeight || source?.naturalHeight;
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, 640, 360);
  sctx.fillStyle = '#000';
  sctx.fillRect(0, 0, 320, 180);
  if (!w || !h) return false;
  const k = Math.min(640 / w, 360 / h), dw = w * k, dh = h * k;
  ctx.drawImage(source, (640 - dw) / 2, (360 - dh) / 2, dw, dh);
  sctx.drawImage(source, (320 - dw / 2) / 2, (180 - dh / 2) / 2, dw / 2, dh / 2);
  return true;
}

function drawOverlay(ax, ay, offset) {
  ctx.lineWidth = 2;
  ctx.strokeStyle = offset !== null && offset <= LOCK_RADIUS ? '#3cdc78' : '#f5cd41';
  ctx.beginPath(); ctx.arc(ax, ay, LOCK_RADIUS * 180, 0, Math.PI * 2); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(ax - 10, ay); ctx.lineTo(ax + 10, ay); ctx.moveTo(ax, ay - 10); ctx.lineTo(ax, ay + 10); ctx.stroke();
  if (offset !== null) {
    ctx.strokeStyle = '#3cd2f0';
    ctx.strokeRect(blob.x0 * 2, blob.y0 * 2, (blob.x1 - blob.x0 + 1) * 2, (blob.y1 - blob.y0 + 1) * 2);
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(blob.x * 2, blob.y * 2); ctx.stroke();
  }
  if (round && countdown > 0) {
    ctx.fillStyle = '#fff'; ctx.font = 'bold 96px system-ui'; ctx.textAlign = 'center';
    ctx.fillText(Math.ceil(countdown), 320, 213);
  }
}

let last = performance.now();
function frame(t) {
  const gap = (t - last) / 1000;
  last = t;
  const dt = Math.min(gap, 0.1);
  padButtons();
  flyDrone(t);
  driveBolt(t);

  let offset = null;
  const ax = 320, ay = 360 * Number($('aimY').value) / 100;
  if (drawFrame()) {
    try {
      blob = findBlob(sctx.getImageData(0, 0, 320, 180).data, 320, 180,
        { hue, tolerance: Number($('tolerance').value), minSat: Number($('sat').value) / 100 }, blob);
    } catch { blob = null; }
    if (blob) offset = Math.hypot(blob.x * 2 - ax, blob.y * 2 - ay) / 180;
    drawOverlay(ax, ay, offset);
  }

  if (round) {
    if (gap > 1) endRound(false);          // tab was hidden
    else if (countdown > 0) {
      countdown -= dt;
      if (countdown <= 0) say('Track it!');
    } else {
      round.update(dt, offset);
      if (round.done) endRound(true);
    }
  }
  $('hTime').textContent = round ? Math.ceil(round.timeLeft) : '-';
  if (round || lastResult) $('hScore').textContent = Math.round((round ?? lastResult).score);
  $('hMult').textContent = `x${round?.multiplier ?? 1}`;
  $('hLock').textContent = `${(round?.streak ?? 0).toFixed(1)}s`;
  $('hSeen').textContent = offset === null ? 'lost' : offset <= LOCK_RADIUS ? 'LOCK' : 'seen';
  requestAnimationFrame(frame);
}

addEventListener('visibilitychange', () => { if (document.hidden) { bolt.stop(boltHeading); keys.clear(); } });
addEventListener('pagehide', () => bolt.stop(boltHeading));

refreshPads();
showBoard();
findBridge();
requestAnimationFrame(frame);
