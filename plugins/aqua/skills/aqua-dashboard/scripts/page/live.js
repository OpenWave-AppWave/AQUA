// Keeps the whole page in step with the project's files, whichever tab is open,
// whoever changes them: this chat, a terminal, an editor. And says in the header
// where the project stands.
let online = true, badState = 0;
const late = new Set(), news = new Set(), fresh = new Set();  // tabs to draw again; those with something new; spec files not looked at yet

// Checked and all tasks of a spec's tasks.md, null without any.
function tasksOf(sp) {
  const all = ((sp && sp.files['tasks.md']) || '').match(/^\s*[-*] \[[ xX]\]/gm);
  return all && {done: all.filter(x => !x.endsWith('[ ]')).length, all: all.length};
}
const specOf = i => i && i.spec ? P.specs.find(x => x.id === i.spec.replace(/^specs\//, '').replace(/\/$/, '')) : null;
const bar = t => t ? `<div class="tasks" title="${t.done} of ${t.all} tasks done"><i><b style="width:${Math.round(100 * t.done / t.all)}%"></b></i>${t.done}/${t.all} tasks</div>` : '';

// The stage AQUA is at: the first one not done. Finalize waits for the queue.
function stageNow() {
  const s = P.state || {}, open = Object.entries(s.stages || {}).filter(([k, v]) => v === 'pending' || k === 'adapt' && v !== 'done').map(([k]) => k);
  const queue = (s.features || {}).queue || [];
  return open.find(k => k !== 'finalize' || !queue.length) || '';
}

function where() {
  if (!P || !P.state) return '';
  if (P.state.error) return P.state.error;
  if (W && W.item) { const t = tasksOf(specOf(W.item)); return `${W.item.title || W.item.id}: ${stepNow(W.item)}` + (t ? `, ${t.done}/${t.all} tasks` : ''); }
  const s = stageNow(), next = ((P.state.features || {}).queue || [])[0];
  return s ? 'Stage: ' + s : next ? 'Next: ' + (next.title || next.id) : 'Nothing in the queue';
}

function drawStatus() {
  const asks = runList.some(r => r.waiting), works = runList.some(r => r.status === 'running') || conversations().some(g => isLive(g.key));
  const html = !online ? '<i class="dot bad"></i>The dashboard has stopped. Start it again with <code>aqua .</code>'
    : `<i class="dot ${asks ? 'warn' : 'ok'} ${works ? 'beat' : ''}"></i><span>${asks ? 'Claude needs your answer' : works ? 'Claude is working' : 'Live'}</span>${where() ? `<b>${esc(where())}</b>` : ''}`;
  if ($('status').dataset.html !== html) { $('status').innerHTML = html; $('status').dataset.html = html; }
}

// Not under the user's hands: an agent being edited, text being selected.
function inUse(name) {
  if (name === 'agents' && $('editor') && !$('editor').hidden) return true;
  const sel = getSelection();
  return !sel.isCollapsed && $(name).contains(sel.anchorNode);
}

function redraw() {
  for (const name of late) {
    if (inUse(name)) continue;
    late.delete(name);
    const box = $(name), at = [box, ...box.querySelectorAll('.list')].map(x => x.scrollTop);
    draws[name]();
    [box, ...box.querySelectorAll('.list')].forEach((x, i) => { x.scrollTop = at[i] || 0; });
    if (news.delete(name) && box.hidden) document.querySelector(`nav [data-tab="${name}"]`).classList.add('news');
  }
}

async function loadProject() {
  const path = P.path, next = await api('/api/project?path=' + encodeURIComponent(path) + '&seen=' + encodeURIComponent(P.stamp));
  if (path !== P.path || next.same) return;
  // A file caught in the middle of being written: ask once more before showing it.
  if (next.state && next.state.error && !badState++) return;
  badState = 0;
  const same = k => JSON.stringify(next[k]) === JSON.stringify(P[k]), old = P;
  if (!same('state')) { late.add('overview'); late.add('agents'); news.add('overview'); }
  if (!same('agents')) { late.add('agents'); news.add('agents'); }
  if (!same('specs')) {
    late.add('specs'); news.add('specs');
    for (const s of next.specs) for (const f in s.files) if (((old.specs.find(x => x.id === s.id) || {files: {}}).files)[f] !== s.files[f]) fresh.add(s.id + '/' + f);
  }
  P = next;
  title();
  if (late.size) renderSide();
}

let liveBusy = false;
async function live() {
  if (liveBusy || !P || document.hidden) return;
  liveBusy = true;
  try {
    await loadProject();
    online = true;
    redraw();
    if ($('claude').hidden) await runs();
    await loadWork();
  } catch (e) { if (e instanceof TypeError && !(await fetch('/app.css', {cache: 'no-store'}).catch(() => null))) online = false; }  // else the next round tries again
  liveBusy = false;
  drawStatus();
}
setInterval(live, 2000);
document.addEventListener('visibilitychange', live);
