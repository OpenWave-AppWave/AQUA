// The product map. M is what the server last said, mapSel the file on screen
// ('' for a new process), mapEdit the text being edited and the version it began from.
let M = {docs: []}, mapSel = null, mapMode = 'view', mapEdit = null, mapRun = null;
const mapDoc = () => M.docs.find(d => d.name === mapSel);

function mapBadges(d) {
  const kind = {live: 'ok', planned: 'warn', changing: 'warn'}[d.status];
  return (d.status ? `<span class="badge ${kind || ''}">${esc(d.status)}</span>` : '')
    + (d.approval === 'approved' && d.status !== 'live' ? '<span class="badge ok">approved</span>' : d.approval === 'open' || d.approval === 'changed' ? '<span class="badge warn">needs approval</span>' : '')
    + (d.behind.length ? '<span class="badge warn">code changed</span>' : '') + (d.problems.length ? '<span class="badge bad">problem</span>' : '');
}

function mapList() {
  const heads = {flow: 'Processes', page: 'Other diagrams'};
  $('mapList').innerHTML = `<button class="primary" data-map="">New process</button>` + M.docs.map((d, i) =>
    `${heads[d.kind] && (M.docs[i - 1] || {}).kind !== d.kind ? `<div class="group-label">${heads[d.kind]}</div>` : ''}<button data-map="${esc(d.name)}" aria-current="${d.name === mapSel}"><div>${esc(d.title)}</div><span class="muted">${mapBadges(d)}</span></button>`).join('');
}

function mapBody() {
  const d = mapDoc();
  $('mapPrompt').placeholder = d ? `What should change in “${d.title}”?  (Enter sends)` : 'Paste client notes, a transcript or an idea. AQUA draws the processes, screens and data flow.';
  $('mapFromCode').hidden = !!d;
  if (!d) return `<div class="empty"><div><h2 style="justify-content:center">${M.docs.length ? 'A new process' : 'No product map yet'}</h2><p class="muted">Describe what someone wants to get done, or let AQUA draw what the code does today.</p></div></div>`;
  const list = (title, rows, cls = '') => rows.length ? `<div class="notice ${cls}"><b>${title}</b><ul>${rows.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>` : '';
  const canApprove = M.technical && (['planned', 'changing'].includes(d.status) && d.approval !== 'approved' || ['open', 'changed'].includes(d.approval));
  const bar = `<div class="mapbar">${mapBadges(d)}${d.features.map(f => `<span class="badge">${esc(f)}</span>`).join('')}<span style="flex:1"></span>
    ${mapMode === 'edit' ? '<button class="sm primary" data-map-do="save">Save</button><button class="sm" data-map-do="cancel">Cancel</button>'
      : `${d.before ? `<button class="sm" data-map-do="compare">${mapMode === 'compare' ? 'Only the new version' : 'Before / after'}</button>` : ''}<button class="sm" data-map-do="edit">Edit text</button>${canApprove ? '<button class="sm primary" data-map-do="approve">Approve</button>' : ''}`}</div>`;
  if (mapMode === 'edit') return bar + `<div class="err" id="mapError"></div><div class="two"><textarea id="mapText" class="code" aria-label="Text of ${esc(d.title)}">${esc(mapEdit.text)}</textarea><div id="mapPreview">${md(mapEdit.text)}</div></div>`;
  const notes = `<div class="err" id="mapError"></div>` + (d.approval === 'changed' ? '<div class="notice">The design changed after you approved it. Its code waits until you approve this version.</div>' : '')
    + list('What does not hold', d.problems, 'err') + list('The code changed in commits that did not update this flow', d.behind);
  if (mapMode === 'compare' && d.before) return bar + notes + `<div class="two"><div><h3 class="side">Before</h3>${md(d.before)}</div><div><h3 class="side">After</h3>${md(d.text)}</div></div>`;
  return bar + notes + `<div class="one">${md(d.text)}</div>`;
}

function renderMap() {
  if (mapSel === null || mapSel && !mapDoc()) { mapSel = M.docs.length ? M.docs[0].name : ''; mapMode = 'view'; }
  mapList();
  const at = $('mapBody').scrollTop;
  $('mapBody').innerHTML = mapBody();
  $('mapBody').scrollTop = at;
}

// Redrawn only when something changed, and never under the user's own edit.
// Says whether the map is a new one.
async function loadMap() {
  const path = P.path, next = await api('/api/map?path=' + encodeURIComponent(path));
  if (path !== P.path || JSON.stringify(next) === JSON.stringify(M)) return false;
  M = next;
  if (mapMode === 'edit' && mapDoc()) mapList(); else renderMap();
  return true;
}

async function mapDo(what) {
  const d = mapDoc();
  if (what === 'edit') { mapEdit = {text: d.text, hash: d.hash}; mapMode = 'edit'; }
  else if (what === 'cancel') { if (mapEdit.text !== d.text && !confirm('Drop your changes?')) return; mapMode = 'view'; }
  else if (what === 'compare') mapMode = mapMode === 'compare' ? 'view' : 'compare';
  else try {
    const save = what === 'save';
    M = await api('/api/map/' + what, {path: P.path, name: d.name, hash: save ? mapEdit.hash : d.hash, text: save ? mapEdit.text : undefined});
    mapMode = 'view';
  } catch (e) { $('mapError').textContent = e.message; $('mapBody').scrollTop = 0; return; }
  renderMap();
}

// A change in plain words is a run of /aqua map. Each flow has its own
// session: the next request about it goes on from there, whatever chat is open on
// the Work tab, and another flow starts a new one.
async function mapAsk(text) {
  text = text.trim();
  if (!text && !kept.mapPrompt.length) return $('mapPrompt').focus();
  const d = mapDoc(), last = mapRun && mapRun.path === P.path ? mapRun : null, same = last && last.flow === mapSel;
  if (last && last.status === 'running') return mapState('Claude is still working on the last request.');
  try {
    const files = await filesOf('mapPrompt');
    mapRun = await api('/api/run', {path: P.path, files, prompt: '/aqua map ' + (d ? `In ${d.rel}: ` : '') + (text || 'use the attached files'), ...choices(), agent: '', resume: same ? last.session : '', after: same ? last.id : ''});
    mapRun.flow = mapSel;
    $('mapPrompt').value = '';
    dropFiles('mapPrompt');
    mapState();
  } catch (e) { mapState(e.message); }
}

function mapState(message) {
  const r = mapRun && P && mapRun.path === P.path ? mapRun : null;
  $('mapStatus').hidden = !r && !message;
  $('mapStatus').innerHTML = (message ? `<span class="err">${esc(message)}</span>` : '') + (r ? (r.waiting ? '<span class="badge warn">Claude needs your answer</span>'
    : r.status === 'running' ? '<span class="badge warn">Claude is drawing…</span>' : badge(r.status)) + `<button class="sm ${r.waiting ? 'primary' : ''}" data-run="${esc(r.id)}">${r.waiting ? 'Answer' : 'Open the chat'}</button>` : '');
}

let mapBusy = false;
setInterval(async () => {
  if (mapBusy || !P || $('map').hidden) return;
  mapBusy = true;
  try {
    if (mapRun && mapRun.status === 'running') {
      const r = (await api('/api/runs')).find(x => x.id === mapRun.id);
      if (r && (r.status !== mapRun.status || r.waiting !== mapRun.waiting)) { mapRun = {...r, flow: mapRun.flow}; mapState(); } else if (r) mapRun = {...r, flow: mapRun.flow};
    }
  } catch { /* the server is gone or busy; the next round tries again */ }
  mapBusy = false;
}, 2000);

