// The user's own shell under every tab. xterm.js draws it; it comes from the CDN
// at a pinned version, checked against its hash, when the first terminal opens.
const XTERM = 'https://cdn.jsdelivr.net/npm/@xterm/';
const XTERM_FILES = [['xterm@6.0.0/css/xterm.css', 'sha384-n2n7twoohnW+d3myBKaUgl7DSiwidw6MkQy9oesGzkPpMjejKRR3XlnD+5yCdtBD'],
  ['xterm@6.0.0/lib/xterm.js', 'sha384-f/1U6Z9wM4D71a5eRXEZnyOTMOvjqxr2XLwh+Go1OvIl3L3tOcvUrzudnhbECwl4'],
  ['addon-fit@0.11.0/lib/addon-fit.js', 'sha384-txoiwu4RR2GD3qySbaj+BbzibkLbSJRcfqGYMu6z1EqHil4A2dyBiBW5dlacG6OR']];
let terms = [], shownTerm = null, xtermReady = null;

function loadXterm() {
  return xtermReady ||= (async () => {
    for (const [file, integrity] of XTERM_FILES) await new Promise((ok, no) => {
      const css = file.endsWith('.css'), el = document.createElement(css ? 'link' : 'script');
      Object.assign(el, {integrity, crossOrigin: 'anonymous', onload: ok, onerror: () => no(new Error('The terminal could not be loaded. It needs the internet the first time.'))});
      if (css) { el.rel = 'stylesheet'; el.href = XTERM + file; } else el.src = XTERM + file;
      document.head.append(el);
    });
  })().catch(e => { xtermReady = null; throw e; });
}

const termSay = text => { $('termNote').textContent = text || ''; };
const termPost = (what, body) => api('/api/term/' + what, body);

function termTheme() {
  const css = getComputedStyle(document.documentElement), v = n => css.getPropertyValue(n).trim(), dark = document.documentElement.dataset.theme === 'dark';
  return {background: v('--background'), foreground: v('--foreground'), cursor: v('--foreground'), selectionBackground: dark ? '#3f3f46' : '#bfdbfe',
    ...(dark ? {} : {black: '#18181b', red: '#b91c1c', green: '#15803d', yellow: '#a16207', blue: '#1d4ed8', magenta: '#a21caf', cyan: '#0e7490', white: '#71717a',
      brightBlack: '#71717a', brightRed: '#dc2626', brightGreen: '#16a34a', brightYellow: '#ca8a04', brightBlue: '#2563eb', brightMagenta: '#c026d3', brightCyan: '#0891b2', brightWhite: '#3f3f46'})};
}

// One terminal on the page. `old`: it ran before this page came, so its output is replayed.
function makeTerm({id, name}, old) {
  const box = document.createElement('div'), x = new Terminal({fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace', fontSize: 13, theme: termTheme(), scrollback: 5000, macOptionIsMeta: false}), fit = new FitAddon.FitAddon();
  const t = {id, name, box, x, fit, path: P.path, at: 0, source: null, typed: '', busy: false, quiet: old};
  box.className = 'term-box'; $('termBody').append(box);
  x.loadAddon(fit); x.open(box);
  x.attachCustomKeyEventHandler(e => !isTermKey(e));
  x.onTitleChange(s => { t.name = s || name; termTabs(); });
  // While old output is replayed, xterm answers the questions programs asked back then; nobody waits for that.
  x.onData(s => { if (!t.quiet) { t.typed += s; termType(t); } });
  x.onResize(({cols, rows}) => termPost('resize', {id, cols, rows}).catch(() => {}));
  terms.push(t);
  return t;
}

// Keys go one request after another, so they arrive in the order they were typed.
async function termType(t) {
  if (t.busy) return;
  t.busy = true;
  while (t.typed) {
    const text = t.typed; t.typed = '';
    try { await termPost('input', {id: t.id, text}); termSay(); } catch (e) { termSay(e instanceof TypeError ? 'The dashboard has stopped.' : e.message); }
  }
  t.busy = false;
}

// Only the terminal on screen is followed; another one catches up when it is shown.
function termFollow(t) {
  terms.forEach(o => { if (o !== t && o.source) { o.source.close(); o.source = null; } });
  if (!t || t.source) return;
  const s = t.source = new EventSource(`/api/term/stream?id=${t.id}&from=${t.at}&t=` + encodeURIComponent(T));
  s.onmessage = e => { t.at = +e.lastEventId; t.x.write(Uint8Array.from(atob(e.data), c => c.charCodeAt(0))); };
  s.addEventListener('ready', () => t.x.write('', () => { t.quiet = false; }));
  s.addEventListener('end', () => termGone(t));
  s.onerror = () => { if (s.readyState === EventSource.CLOSED && t.source === s) termGone(t); };
}

function termGone(t) {
  if (!terms.includes(t)) return;
  if (t.source) t.source.close();
  terms = terms.filter(o => o !== t);
  t.x.dispose(); t.box.remove();
  if (shownTerm !== t) return termTabs();
  shownTerm = null;
  const next = terms.filter(o => P && o.path === P.path).pop();
  if (next) termShow(next); else termClose();
}

function termTabs() {
  const mine = terms.filter(t => P && t.path === P.path);
  $('termTabs').innerHTML = mine.map(t => `<span class="term-tab" aria-current="${t === shownTerm}"><button data-term="${t.id}" title="${esc(t.name)}">${esc(t.name)}</button><button data-term-end="${t.id}" aria-label="Close ${esc(t.name)}" title="Close: what runs in it stops">×</button></span>`).join('');
}

function termShow(t) {
  shownTerm = t;
  terms.forEach(o => { o.box.hidden = o !== t; });
  termTabs();
  if (!t) return termFollow(null);
  t.fit.fit(); termFollow(t); t.x.focus();
}

async function termNew() {
  try {
    await loadXterm();
    termShow(makeTerm(await termPost('open', {path: P.path}), false));
    termSay();
  } catch (e) { termSay(e.message); }
}

// Opens the panel with the terminals this project has, or a first one.
let termOpening = false;
async function termOpen() {
  if (!P || termOpening) return;
  termOpening = true;
  $('term').hidden = false; localStorage.aquaTerm = '1';
  $('termToggle').setAttribute('aria-expanded', 'true');
  try {
    await loadXterm();
    const path = P.path;
    for (const x of await api('/api/term/list?path=' + encodeURIComponent(path))) if (!terms.some(t => t.id === x.id)) makeTerm(x, true);
    const mine = terms.filter(t => t.path === P.path);
    termSay();
    if (mine.length) termShow(mine.includes(shownTerm) ? shownTerm : mine[mine.length - 1]); else { termShow(null); await termNew(); }
  } catch (e) { termSay(e.message); }
  termOpening = false;
}

function termClose() {
  $('term').hidden = true; localStorage.aquaTerm = '';
  $('termToggle').setAttribute('aria-expanded', 'false');
  termFollow(null);
}
const termToggle = () => $('term').hidden ? termOpen() : termClose();

// What is selected, or the last lines, goes into the message to Claude.
function termToChat() {
  if (!shownTerm) return;
  let text = shownTerm.x.getSelection();
  if (!text.trim()) {
    const b = shownTerm.x.buffer.active, lines = [];
    for (let i = 0; i < b.length; i++) { const l = b.getLine(i), s = l.translateToString(true); if (l.isWrapped && lines.length) lines[lines.length - 1] += s; else lines.push(s); }
    while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
    text = lines.slice(-60).join('\n');
  }
  tab('claude');
  const box = $('prompt');
  box.value = (box.value.trim() ? box.value.trimEnd() + '\n\n' : '') + 'From my terminal:\n```\n' + text.trim() + '\n```\n';
  box.focus(); box.selectionStart = box.selectionEnd = box.value.length; box.scrollTop = box.scrollHeight;
}

const isTermKey = e => e.ctrlKey && !e.metaKey && !e.altKey && e.code === 'Backquote';
document.addEventListener('keydown', e => { if (isTermKey(e)) { e.preventDefault(); termToggle(); } });
$('termToggle').onclick = termToggle;
$('termNew').onclick = termNew;
$('termHide').onclick = termClose;
$('termAsk').onclick = termToChat;
$('termTabs').onclick = e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.term) return termShow(terms.find(t => t.id === b.dataset.term));
  const t = terms.find(o => o.id === b.dataset.termEnd);
  termPost('end', {id: t.id}).catch(() => {}).finally(() => termGone(t));
};
// Drag the upper edge to make it taller.
const termHeight = h => { $('term').style.height = Math.max(120, Math.min(h, innerHeight - 340)) + 'px'; };
termHeight(+localStorage.aquaTermHeight || 280);
$('termEdge').onpointerdown = e => {
  e.preventDefault(); $('termEdge').setPointerCapture(e.pointerId);
  const bottom = $('term').getBoundingClientRect().bottom;
  $('termEdge').onpointermove = m => termHeight(bottom - m.clientY);
  $('termEdge').onpointerup = () => { $('termEdge').onpointermove = null; localStorage.aquaTermHeight = $('term').offsetHeight; };
};
new ResizeObserver(() => { if (shownTerm && !$('term').hidden) shownTerm.fit.fit(); }).observe($('termBody'));
new MutationObserver(() => terms.forEach(t => { t.x.options.theme = termTheme(); })).observe(document.documentElement, {attributeFilter: ['data-theme']});
