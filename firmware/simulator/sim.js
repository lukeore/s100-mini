// S100 Tree web simulator (firmware_spec SW-08, plc_sim.md Phase 3).
// Loads MicroPython (WebAssembly), copies the application/ sources into its filesystem
// and drives hal_web.py from the browser's animation loop.
import { loadMicroPython } from 'https://cdn.jsdelivr.net/npm/@micropython/micropython-webassembly-pyscript@1.29.0-6/micropython.mjs';

const $ = (s) => document.querySelector(s);
const logEl = $('#log');
let hw = null;            // hal_web module proxy
let layout = null;
let face = 'front';
let target = 'sim';
let serial = null;        // { port, writer }
const history = [];
let histPos = 0;
let plcFile = false;      // application/plcapp.iplc was loaded

// ---------------- console ----------------
function log(text, cls = '') {
  const atEnd = logEl.scrollTop + logEl.clientHeight >= logEl.scrollHeight - 4;
  const line = document.createElement('div');
  if (cls) line.className = cls;
  line.textContent = text;
  logEl.appendChild(line);
  while (logEl.childNodes.length > 600) logEl.removeChild(logEl.firstChild);
  if (atEnd) logEl.scrollTop = logEl.scrollHeight;
}
function classify(l) {
  if (l.startsWith('ERR')) return 'err';
  if (l.startsWith('FAULT')) return 'ev';
  if (l.startsWith('--')) return 'sys';
  return '';
}

// ---------------- loading ----------------
async function boot() {
  const msg = $('#load-msg');
  if (location.protocol === 'file:') {
    msg.innerHTML = 'WebAssembly cannot load from a file:// page. Run <code>python firmware/simulator/serve.py</code> and open the address it prints.';
    return;
  }
  msg.textContent = 'Downloading the interpreter…';
  const mp = await loadMicroPython({
    stdout: (t) => log(t, 'sys'),
    stderr: (t) => log(t, 'err'),
  });
  msg.textContent = 'Loading application files…';
  const manifest = await (await fetch('manifest.json', { cache: 'no-store' })).json();
  const files = manifest.files.map((f) => ['../application/' + f, '/app/' + f]);
  for (const [url, dst] of manifest.lib || []) files.push([url, '/app/' + dst]);   // ironplc VM (SW-09)
  files.push(['hal_web.py', '/app/hal_web.py']);
  for (const [url, dst] of files) {
    const r = await fetch(url, { cache: 'no-store' });
    if (!r.ok) throw new Error('fetch ' + url + ': ' + r.status);
    mkdirs(mp.FS, dst);
    mp.FS.writeFile(dst, await r.text());
  }
  if (manifest.plc) {                                   // PLC program, binary (PLC-01)
    const r = await fetch('../application/' + manifest.plc, { cache: 'no-store' });
    if (r.ok) { mp.FS.writeFile('/app/plcapp.iplc', new Uint8Array(await r.arrayBuffer())); plcFile = true; }
  }
  layout = await (await fetch('assets/layout.json')).json();
  mp.runPython("import sys\nsys.path.insert(0, '/app')\nimport hal_web\nhal_web.init('tree')");
  hw = mp.pyimport('hal_web');
  buildSegments();
  buildController();
  buildTree();
  wire();
  $('#loading').classList.add('gone');
  log('-- simulator started: firmware ' + versionOf(mp) + ', ' + manifest.files.length + ' application files --', 'sys');
  if (new URLSearchParams(location.search).has('selftest')) selftest();
  else requestAnimationFrame(frame);
}

// ---------------- ?selftest: scripted scenario on a synthetic clock ----------------
function selftest() {
  let t = 0;
  let st = null;
  let failed = 0;
  const run = (ms) => {
    for (let k = 0; k < ms; k += 10) hw.advance((t += 10));
    st = JSON.parse(hw.state());
    render(st);
  };
  const check = (name, ok) => {
    if (!ok) failed++;
    log((ok ? 'PASS ' : 'FAIL ') + name, ok ? 'tx' : 'err');
  };
  const press = (n, ms) => { setBtn(n, true); run(ms); setBtn(n, false); run(80); };
  hw.advance(0);
  run(3500);
  check('boots to RUN with Tree v1', st.state === 'RUN' && st.anc_en === 1 && st.code === 'ID1');
  check('display shows 0.1 (function 01, Hz DP)', st.text === '0.1');
  check('pixels lit', st.pixels.some((v) => v > 0));
  check('current within 300 mA', st.hw_ma <= 300.5);
  check('USB total within 480 mA', st.usb.total <= st.usb.budget && st.usb.segs === 9);   // "0.1" = 6 + DP + 2
  press(1, 150);
  check('BTN1 selects function 02', st.fn === 2);
  hw.command('FN 6'); run(50);
  check('FN 6 over CDC#2', st.fn === 6);
  hw.set_input('extra_load_ma', 500); run(200);
  check('overcurrent -> F1, ANC off', st.faults.includes('F1') && st.anc_en === 0 && st.text === 'F1');
  hw.set_input('extra_load_ma', 0);
  hw.command('ANC ON'); run(200);
  check('ANC ON recovers', st.anc_en === 1);
  hw.set_input('board', 'none'); run(1200);
  check('unplug while running -> F3', st.faults.includes('F3') && st.anc_en === 0);
  run(3000);
  check('no board -> "--"', st.text === '--');
  hw.set_input('board', 'tree'); run(1500);
  check('replug -> running again', st.anc_en === 1);
  hw.command('FN 4'); run(1500);
  press(1, 1100);                                      // PLC mode (firmware_spec §7)
  if (plcFile) {
    check('BTN1 long enters PLC mode', st.plc && st.plc_saved);
    press(1, 1100);
    check('BTN1 long leaves PLC mode', !st.plc && !st.plc_saved && st.fn === 4);
  } else {
    check('BTN1 long without plcapp.iplc -> "nP"', !st.plc && st.text === 'nP');
  }
  document.title = failed ? 'SELFTEST FAIL ' + failed : 'SELFTEST PASS';
  log('-- selftest ' + (failed ? 'FAILED: ' + failed : 'passed') + ' --', failed ? 'err' : 'sys');
}

function versionOf(mp) {
  return mp.pyimport('board_constants').VERSION;
}

function mkdirs(FS, path) {
  const parts = path.split('/').slice(1, -1);
  let p = '';
  for (const part of parts) {
    p += '/' + part;
    try { FS.mkdir(p); } catch (e) { /* exists */ }
  }
}

// ---------------- 7-segment display ----------------
// port bit order: 0 f, 1 e, 2 a, 3 g, 4 d, 5 b, 6 c, 7 DP
const segEls = [[], []];
function hbar(x, y, l, t) {
  return `${x},${y + t / 2} ${x + t / 2},${y} ${x + l - t / 2},${y} ${x + l},${y + t / 2} ${x + l - t / 2},${y + t} ${x + t / 2},${y + t}`;
}
function vbar(x, y, l, t) {
  return `${x + t / 2},${y} ${x + t},${y + t / 2} ${x + t},${y + l - t / 2} ${x + t / 2},${y + l} ${x},${y + l - t / 2} ${x},${y + t / 2}`;
}
function buildSegments() {
  const svg = $('#seg');
  const ns = 'http://www.w3.org/2000/svg';
  const t = 10;
  [40, 130].forEach((ox, d) => {
    const oy = 14;
    const shapes = [
      vbar(ox, oy + 5, 52, t),          // f
      vbar(ox, oy + 59, 52, t),         // e
      hbar(ox + 5, oy, 52, t),          // a
      hbar(ox + 5, oy + 54, 52, t),     // g
      hbar(ox + 5, oy + 108, 52, t),    // d
      vbar(ox + 52, oy + 5, 52, t),     // b
      vbar(ox + 52, oy + 59, 52, t),    // c
    ];
    shapes.forEach((pts) => {
      const p = document.createElementNS(ns, 'polygon');
      p.setAttribute('points', pts);
      p.setAttribute('class', 's');
      svg.appendChild(p);
      segEls[d].push(p);
    });
    const dp = document.createElementNS(ns, 'circle');
    dp.setAttribute('cx', ox + 74); dp.setAttribute('cy', oy + 114); dp.setAttribute('r', 6);
    dp.setAttribute('class', 's');
    svg.appendChild(dp);
    segEls[d].push(dp);
    const lab = document.createElementNS(ns, 'text');
    lab.setAttribute('x', ox + 74); lab.setAttribute('y', oy + 134); lab.setAttribute('text-anchor', 'middle');
    lab.textContent = d ? '%' : 'Hz';
    svg.appendChild(lab);
  });
}

// ---------------- boards ----------------
const SEG_LED = [[6, 5, 1, 7, 4, 2, 3, 8], [14, 13, 9, 15, 12, 10, 11, 16]];
const ledEls = {};
const pxEls = {};
const swEls = {};

function boardEl(view, extraClass) {
  const v = layout[view];
  const wrap = document.createElement('div');
  wrap.className = 'board ' + (extraClass || '');
  wrap.dataset.view = view;
  const img = document.createElement('img');
  img.src = v.image; img.alt = view.replace('_', ' '); img.draggable = false;
  wrap.appendChild(img);
  return [wrap, v];
}
function place(el, v, xy) {
  el.style.left = (100 * xy[0] / v.width) + '%';
  el.style.top = (100 * xy[1] / v.height) + '%';
}

function buildController() {
  const [wrap, v] = boardEl('controller');
  for (const [ref, xy] of Object.entries(v.items)) {
    if (ref.startsWith('LED')) {
      const d = document.createElement('div');
      d.className = 'dot seg-led';
      place(d, v, xy);
      wrap.appendChild(d);
      ledEls[+ref.slice(3)] = d;
    } else {
      const b = document.createElement('button');
      b.className = 'sw';
      b.title = ref + (ref === 'SW1' ? ' (BTN1)' : ' (BTN2)');
      place(b, v, xy);
      wrap.appendChild(b);
      swEls[ref] = b;
      holdable(b, ref === 'SW1' ? 1 : 2);
    }
  }
  $('#controller').replaceWith(wrap);
  wrap.id = 'controller';
}

const FACES = {
  front: [['tree_a_front', 'A front'], ['tree_b_front', 'B front']],
  back: [['tree_a_back', 'A back'], ['tree_b_back', 'B back']],
};
function buildTree() {
  const tree = $('#tree');
  tree.innerHTML = '';
  for (const k in pxEls) delete pxEls[k];
  for (const [view, cap] of FACES[face]) {
    const [wrap, v] = boardEl(view);
    wrap.style.width = '48%';
    for (const [ref, xy] of Object.entries(v.items)) {
      const d = document.createElement('div');
      d.className = 'dot px';
      d.title = 'Pixel ' + ref.slice(1);
      place(d, v, xy);
      wrap.appendChild(d);
      pxEls[+ref.slice(1)] = d;
    }
    const c = document.createElement('div');
    c.className = 'cap';
    c.textContent = cap;
    wrap.appendChild(c);
    tree.appendChild(wrap);
  }
}

// ---------------- inputs ----------------
const held = { 1: false, 2: false };
function setBtn(n, on) {
  if (n === 3) { setBtn(1, on); setBtn(2, on); return; }
  held[n] = on;
  hw.set_input('btn' + n, on ? 1 : 0);
}
function holdable(el, n) {
  el.addEventListener('pointerdown', (e) => { e.preventDefault(); el.setPointerCapture(e.pointerId); setBtn(n, true); });
  const up = () => setBtn(n, false);
  el.addEventListener('pointerup', up);
  el.addEventListener('pointercancel', up);
  el.addEventListener('lostpointercapture', up);
}

function send(line) {
  line = line.trim();
  if (!line) return;
  history.push(line); histPos = history.length;
  if (target === 'dev' && serial) {
    log('dev > ' + line, 'tx');
    serial.writer.write(new TextEncoder().encode(line + '\n'));
  } else {
    log('> ' + line, 'tx');
    hw.command(line);
  }
}

function wire() {
  document.querySelectorAll('.key').forEach((k) => holdable(k, +k.dataset.btn));
  const keyMap = { '1': 1, '2': 2, '3': 3 };
  document.addEventListener('keydown', (e) => {
    if (e.target.matches('input, select, textarea') || e.repeat || !(e.key in keyMap)) return;
    setBtn(keyMap[e.key], true);
  });
  document.addEventListener('keyup', (e) => {
    if (e.key in keyMap) setBtn(keyMap[e.key], false);
  });
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('on', x === t));
    face = t.dataset.face;
    buildTree();
  }));
  $('#board').addEventListener('change', (e) => { hw.set_input('board', e.target.value); log('-- plugged: ' + e.target.selectedOptions[0].text + ' --', 'sys'); });
  $('#f-oc').addEventListener('change', (e) => hw.set_input('extra_load_ma', e.target.checked ? 500 : 0));
  $('#f-disp').addEventListener('change', (e) => hw.set_input('display_i2c_fail', e.target.checked ? 1 : 0));
  $('#f-stuck').addEventListener('change', (e) => hw.set_input('board_i2c_stuck', e.target.checked ? 1 : 0));
  $('#f-pong').addEventListener('change', (e) => hw.set_input('dev_p2_responds', e.target.checked ? 1 : 0));
  $('#trip').addEventListener('input', (e) => { hw.set_input('trip_ma', +e.target.value); $('#trip-v').textContent = e.target.value + ' mA'; });
  $('#speed').addEventListener('change', (e) => hw.set_input('speed', +e.target.value));
  $('#pause').addEventListener('click', (e) => {
    const p = !e.target.classList.contains('on');
    e.target.classList.toggle('on', p);
    e.target.textContent = p ? 'Resume' : 'Pause';
    hw.set_input('paused', p ? 1 : 0);
  });
  $('#cycle').addEventListener('click', () => hw.power_cycle());
  $('#cmdform').addEventListener('submit', (e) => { e.preventDefault(); send($('#cmd').value); $('#cmd').value = ''; });
  $('#cmd').addEventListener('keydown', (e) => {
    if (e.key === 'ArrowUp' && histPos > 0) { histPos--; $('#cmd').value = history[histPos]; e.preventDefault(); }
    if (e.key === 'ArrowDown') { histPos = Math.min(history.length, histPos + 1); $('#cmd').value = history[histPos] || ''; e.preventDefault(); }
  });
  document.querySelectorAll('.quick [data-cmd]').forEach((b) => b.addEventListener('click', () => send(b.dataset.cmd)));
  document.querySelectorAll('input[name=tgt]').forEach((r) => r.addEventListener('change', () => { target = r.value; }));
  const c = $('#connect');
  if (!('serial' in navigator)) {
    c.disabled = true;
    c.title = 'WebSerial needs Chrome or Edge';
  }
  c.addEventListener('click', connectDevice);
}

// ---------------- WebSerial (real board, optional) ----------------
async function connectDevice() {
  try {
    const port = await navigator.serial.requestPort();
    await port.open({ baudRate: 115200 });
    serial = { port, writer: port.writable.getWriter() };
    $('#tgt-dev').disabled = false;
    $('#tgt-dev').checked = true;
    target = 'dev';
    $('#connect').textContent = 'Device connected';
    log('-- device connected: commands now go to the board (switch back with "Simulator") --', 'sys');
    const reader = port.readable.pipeThrough(new TextDecoderStream()).getReader();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += value;
      let i;
      while ((i = buf.search(/\r?\n/)) >= 0) {
        const l = buf.slice(0, i);
        buf = buf.slice(i + 1).replace(/^\n/, '');
        if (l) log('dev < ' + l, 'dev');
      }
    }
  } catch (e) {
    log('-- device: ' + e.message + ' --', 'err');
  }
}

// ---------------- render ----------------
function boost(c) { return Math.round(255 * Math.sqrt(c / 255)); }

function render(st) {
  for (const l of st.cdc) log(l, classify(l));
  // display
  for (let d = 0; d < 2; d++) {
    for (let b = 0; b < 8; b++) {
      const on = !!(st.seg[d] & (1 << b));
      segEls[d][b].classList.toggle('on', on);
      const led = ledEls[SEG_LED[d][b]];
      if (led) led.classList.toggle('on', on);
    }
  }
  // tree
  const px = st.pixels;
  for (const [n, el] of Object.entries(pxEls)) {
    const i = (n - 1) * 3;
    const r = px[i] || 0, g = px[i + 1] || 0, b = px[i + 2] || 0;
    const m = Math.max(r, g, b);
    if (!m) { el.style.background = 'transparent'; el.style.boxShadow = 'none'; continue; }
    const c = `rgb(${boost(r)},${boost(g)},${boost(b)})`;
    const k = 4 + 14 * Math.sqrt(m / 255);
    el.style.background = c;
    el.style.boxShadow = `0 0 ${k}px ${k / 2.5}px ${c}`;
  }
  // buttons
  swEls.SW1 && swEls.SW1.classList.toggle('down', held[1]);
  swEls.SW2 && swEls.SW2.classList.toggle('down', held[2]);
  document.querySelectorAll('.key').forEach((k) => {
    const n = +k.dataset.btn;
    k.classList.toggle('down', n === 3 ? held[1] && held[2] : held[n]);
  });
  // chips
  $('#chip-en').classList.toggle('on', !!st.anc_en);
  $('#chip-5v').classList.toggle('on', !!st.anc_5v);
  $('#chip-fault').classList.toggle('bad', !st.fault_n);
  $('#chip-fault').classList.toggle('on', !!st.fault_n);
  $('#chip-state').textContent = st.boot ? 'boot: ' + st.boot : 'ANC ' + st.state;
  $('#chip-time').textContent = (st.uptime_ms / 1000).toFixed(1) + ' s';
  // readout
  const rows = [
    ['Function', st.live ? 'PC live pixels' : `${String(st.fn).padStart(2, '0')} ${st.fn_name}`],
    ['Brightness', st.bri + ' %'],
    ['ANC output', st.user_on ? 'on' : 'off (user)'],
    ['Board ID', st.code + (st.profile ? ` · P${st.profile}` : '')],
    ['DATA', st.data],
    ['Faults', st.faults.length ? st.faults.join(' ') : 'none', st.faults.length ? 'bad' : ''],
    ['Display', `"${st.text}"`],
    ['Buttons', st.stuck ? 'ignored (both held > 30 s)' : 'ok', st.stuck ? 'bad' : ''],
    ['Resets', String(st.resets)],
    ['Saved', st.settings ? `FN ${st.settings.fn}, BRI ${st.settings.bri}` : '–'],
  ];
  const html = rows.map(([k, v, c]) => `<dt>${k}</dt><dd class="${c || ''}">${escapeHtml(v)}</dd>`).join('');
  const ro = $('#readout');
  if (ro.dataset.html !== html) { ro.innerHTML = html; ro.dataset.html = html; }
  const bar = $('#ma-bar');
  bar.style.width = Math.min(100, st.hw_ma / 4.5) + '%';
  bar.classList.toggle('hot', st.hw_ma > 300);
  $('#ma-line').textContent = `ANC current ${st.hw_ma.toFixed(0)} mA (firmware estimate ${st.fw_ma.toFixed(0)}) · limit 300 · trip ${st.trip_ma.toFixed(0)}`;
  const u = st.usb;
  const ub = $('#usb-bar');
  ub.style.width = Math.min(100, u.total / 6) + '%';
  ub.classList.toggle('hot', u.total > u.budget);
  $('#usb-line').textContent = `USB total ${u.total.toFixed(0)} mA of ${u.budget} = XIAO ${u.xiao.toFixed(0)} + display ${u.disp.toFixed(1)} (${u.segs} LEDs) + host ${u.host.toFixed(1)} + ANC ${u.anc.toFixed(0)}`;
  $('#fn-line').textContent = st.code === 'NONE' ? 'No ancillary board plugged in.'
    : st.code !== 'ID1' ? `Board ${st.code}: no pixels to show.`
    : st.anc_en ? 'Pixel n = Dn. The star is pixels 16 (front) and 26 (back).' : 'ANC output is off.';
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function frame(now) {
  try {
    hw.advance(now);
    render(JSON.parse(hw.state()));
  } catch (e) {
    log('simulator error: ' + e.message, 'err');
    console.error(e);
    return;
  }
  requestAnimationFrame(frame);
}

boot().catch((e) => {
  $('#load-msg').textContent = 'Failed to start: ' + e.message;
  console.error(e);
});
