// The Work tab's right side: where the feature stands, what waits for the user,
// and the flows, spec and changes the chat is about.
let W = null, side = 'map', sideFlow = null, sideSpec = null;
const STEPS = [['Research', 'research'], ['Questions', 'questions'], ['Architecture', 'architectureApproved'], ['Spec', 'specify'],
  ['Plan', 'planShown'], ['Code', null], ['Security', 'securityGate'], ['Review', 'excessReview'], ['Tests', 'tests']];

const stepDone = (s, k) => k ? s[k] : s.securityGate || s.excessReview || s.tests;
// The name of the step a feature is at. Architecture is optional, so it is never the missing one.
function stepNow(i) {
  if (String(i.size).toLowerCase() !== 'large') return 'in progress';
  const x = STEPS.find(([, k]) => k !== 'architectureApproved' && !stepDone(i.steps, k));
  return x ? x[0] : 'closing';
}

function stage() {
  const i = W.item;
  if (!i) return `<h2>No feature in progress</h2>` + (W.queue.length ? `<ol class="queue">${W.queue.slice(0, 5).map(q => `<li>${esc(q.title)}</li>`).join('')}</ol>${W.queue.length > 5 ? `<p class="muted" style="margin:0 0 8px">and ${W.queue.length - 5} more in the queue</p>` : ''}<button class="sm" data-say="/aqua next">Build the next one</button>`
    : `<p class="muted" style="margin:0">${W.files.length ? 'Changes since the last commit are below.' : 'The queue is empty. Ask for a change.'}</p>`) + unbuilt();
  const s = i.steps, waits = W.waiting.length;
  // Architecture is optional: shown when it was reviewed or is waiting.
  const steps = STEPS.filter(([, k]) => k !== 'architectureApproved' || s[k] || waits);
  const done = ([, k]) => stepDone(s, k);
  const now = steps.findIndex(x => !done(x));
  return `<h2>${esc(i.title || i.id)} ${i.size ? `<span class="badge">${esc(i.size)}</span>` : ''}</h2>`
    + (String(i.size).toLowerCase() === 'large' ? `<ul class="steps">${steps.map((x, n) => { const v = done(x), skipped = v && v.skipped;
      return `<li class="${skipped ? 'skipped' : v ? 'done' : n === now ? 'now' : ''}" ${skipped ? `title="Skipped: ${esc(v.skipped)}"` : ''}>${x[0]}</li>`; }).join('')}</ul>` : '') + bar(tasksOf(specOf(i)))
    + W.waiting.map((w, n) => `<div class="notice waits" style="margin:12px 0 0"><span style="flex:1">Your approval: <b>${esc(w.title)}</b>. The code waits for it.</span><button class="sm primary" data-wait="${n}">Look at it</button></div>`).join('') + strayed();
}

// Designs nobody is going to build, because no feature in the queue names them.
function unbuilt() {
  const n = W.unbuilt.length;
  return n ? `<div class="notice waits" style="margin:12px 0 0"><span style="flex:1"><b>Not in the queue:</b> ${n} planned process${n > 1 ? 'es' : ''}. ${n > 1 ? 'They' : 'It'} will not be built until ${n > 1 ? 'they are' : 'it is'} split into features.</span><button class="sm primary" data-say="Split the planned processes of the map that no feature builds yet into features. Show me the list and the order first, and queue them after my yes.">Plan features</button></div>` : '';
}

// Changed files of a process this feature is not about.
function strayed() {
  const n = W.files.filter(f => f.outside).length;
  return n && side !== 'changes' ? `<div class="notice waits" style="margin:12px 0 0"><span style="flex:1"><b>Outside the scope:</b> ${n} changed file${n > 1 ? 's belong' : ' belongs'} to another process.</span><button class="sm" data-side="changes">Show</button></div>` : '';
}

const touched = name => W.files.some(f => f.flows.includes(name));

// The labels of the diagram steps whose code changed, from the flow's Code section.
function hitSteps(d) {
  const code = (d.text.split(/^## Code\s*$/m)[1] || '').split(/^## /m)[0], paths = W.files.map(f => f.path), out = [];
  for (const l of code.split('\n')) {
    const m = l.match(/^- (.+?): *`/);
    if (m && [...l.matchAll(/`([^`#]+)(?:#[^`]*)?`/g)].some(r => paths.includes(r[1]))) out.push(...m[1].split(/, */).filter(x => !/^R\d+$/.test(x)));
  }
  return out;
}

function sideMap() {
  if (!M.docs.length) return '<div class="empty" style="height:auto;padding:32px 0"><div><b>No product map yet</b><p class="muted">Start from a process, or draw the ones the code has today.</p><div class="row"><button class="sm primary" data-change="/aqua map ">Map a process</button><button class="sm" data-change="/aqua map from code">Draw from the code</button></div></div></div>';
  const mine = M.docs.filter(d => W.scope.includes(d.name) || touched(d.name)), list = mine.length ? mine : M.docs;
  // Until the user picks one: the flow of the newest change, one of this feature's own when it has any.
  const newest = [...W.files].sort((a, b) => b.changed - a.changed).flatMap(f => f.flows).find(n => n !== 'system' && (!W.scope.length || W.scope.includes(n)));
  const d = M.docs.find(x => x.name === (sideFlow || newest || W.scope[0])) || list[0], hits = hitSteps(d);
  const waits = W.waiting.some(w => w.kind === 'map' && w.name === d.name);
  return `<div class="flows">${(list.includes(d) ? list : [d, ...list]).map(x => `<button data-flow="${esc(x.name)}" aria-current="${x === d}" class="${touched(x.name) ? 'hit' : ''}" title="${touched(x.name) ? 'Its code changed' : ''}">${esc(x.title)}</button>`).join('')}</div>
    <div class="mapbar" style="margin-bottom:8px">${mapBadges(d)}<span style="flex:1"></span><button class="sm" data-change="${esc(`/aqua map In ${d.rel}: `)}" title="Opens a new session about this diagram">Change in new chat</button><button class="sm" data-full="${esc(d.name)}">Open in Map</button>${waits ? `<button class="sm primary" data-approve="map">Approve</button>` : ''}</div>
    <div class="err" id="sideError"></div>${hits.length ? '<p class="key"><b>Blue outline:</b> the code of this step changed.</p>' : ''}
    <div data-hits="${esc(JSON.stringify(hits))}" data-doc="${esc(d.name)}">${md(d.text)}</div>`;
}

function sideSpecs() {
  const want = W.item && W.item.spec ? W.item.spec.replace(/^specs\//, '') : '', review = W.waiting.find(w => w.kind === 'architecture');
  const sp = P.specs.find(x => x.id === (review ? review.name.replace(/^specs\//, '') : want));
  if (!sp) return `<p class="muted">${W.item ? 'This feature has no spec yet.' : 'A spec shows here while a large feature is being built.'} Earlier ones are on the Specs tab.</p>`;
  const names = Object.keys(sp.files), first = review && sp.files['architecture.md'] ? 'architecture.md' : ['tasks.md', 'plan.md', 'spec.md'].find(n => names.includes(n)) || names[0];
  const file = names.includes(sideSpec) ? sideSpec : first;
  return `<div class="flows">${names.map(n => `<button data-specfile="${esc(n)}" aria-current="${n === file}">${esc(n)}</button>`).join('')}</div>
    <div class="err" id="sideError"></div>${review && review.ready && file === 'architecture.md' ? '<div class="mapbar"><span style="flex:1"></span><button class="sm primary" data-approve="architecture">Approve</button></div>' : ''}${md(sp.files[file])}`;
}

const count = (a, r) => a == null ? '' : `<span class="count"><span class="plus">+${a}</span> <span class="minus">−${r}</span></span>`;
const diffHtml = text => '<div class="diff">' + text.split('\n').filter(l => !/^(diff |index |--- |\+\+\+ |new file|deleted file|old mode|new mode|\\ )/.test(l))
  .map(l => `<div class="${l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : l[0] === '@' ? 'at' : ''}">${esc(l) || ' '}</div>`).join('') + '</div>';

function sideChanges() {
  if (!W.files.length) return `<p class="muted">Nothing changed yet${W.item ? ' in this feature' : ''}.</p>`;
  const title = n => (M.docs.find(d => d.name === n) || {title: n}).title, out = W.files.filter(f => f.outside);
  return (out.length ? `<div class="notice"><b>Outside this feature's scope</b><br>${out.length} changed file${out.length > 1 ? 's belong' : ' belongs'} to another process. Look at ${out.length > 1 ? 'them' : 'it'} before you go on.</div>` : '')
    + (W.hidden ? `<p class="muted">${W.untracked} files are not tracked by git; ${W.hidden} of them are not listed. Ignore what does not belong to the project.</p>` : '')
    + [...W.files].sort((a, b) => b.outside - a.outside).map(f => `<details class="file" data-file="${esc(f.path)}"><summary>
      <span class="name">${esc(f.path)}</span>${f.status === 'A' ? '<span class="badge">new</span>' : f.status === 'D' ? '<span class="badge bad">deleted</span>' : ''}${count(f.added, f.removed)}
      ${f.flows.map(n => `<span class="badge ${f.outside ? 'warn' : ''}">${esc(title(n))}</span>`).join('')}${f.unmapped ? '<span class="badge warn">on no flow</span>' : ''}</summary>
      <div class="body muted" style="padding:8px 12px">Loading…</div>${f.status === 'D' ? '' : `<div class="foot"><a href="vscode://file${esc(encodeURI(P.path + '/' + f.path))}">Open in VS Code</a></div>`}</details>`).join('');
}

async function showDiff(box) {
  const body = box.querySelector('.body');
  try {
    const {diff} = await api('/api/diff?path=' + encodeURIComponent(P.path) + '&file=' + encodeURIComponent(box.dataset.file));
    body.outerHTML = `<div class="body">${diffHtml(diff)}</div>`;
  } catch (e) { body.textContent = e.message; }
}
document.addEventListener('toggle', e => { if (e.target.matches && e.target.matches('.file') && e.target.open) showDiff(e.target); }, true);

function renderSide() {
  if (!W || !P) return;
  $('stage').innerHTML = stage();
  $('changeCount').textContent = W.files.length || '';
  document.querySelectorAll('.side .pills [data-side]').forEach(b => { b.classList.toggle('primary', b.dataset.side === side); b.setAttribute('aria-selected', b.dataset.side === side); });
  const box = $('sideBody'), at = box.scrollTop, open = [...box.querySelectorAll('.file[open]')].map(x => x.dataset.file), shown = (box.querySelector('[data-doc]') || {dataset: {}}).dataset.doc;
  box.innerHTML = {map: sideMap, spec: sideSpecs, changes: sideChanges, agents: sideAgents}[side]();
  box.querySelectorAll('.file').forEach(x => { if (open.includes(x.dataset.file)) x.open = true; });
  if (side !== 'map' || (box.querySelector('[data-doc]') || {dataset: {}}).dataset.doc === shown) box.scrollTop = at;
}

// Called for each diagram once it is drawn.
function markSteps(el) {
  const box = el.closest('[data-hits]');
  if (!box) return;
  const flat = s => s.replace(/\s+/g, ' ').trim().toLowerCase(), hits = JSON.parse(box.dataset.hits).map(flat);
  el.querySelectorAll('.node').forEach(n => { if (hits.includes(flat(n.textContent))) n.classList.add('hit'); });
}

async function loadWork() {
  const redrawn = await loadMap(), path = P.path, next = await api('/api/work?path=' + encodeURIComponent(path));
  if (path !== P.path) return;
  const changed = JSON.stringify(next) !== JSON.stringify(W);
  W = next;
  if (redrawn || changed) renderSide();
}

async function approveSide(kind) {
  try {
    if (kind === 'map') {
      const name = document.querySelector('#sideBody [data-doc]').dataset.doc, d = M.docs.find(x => x.name === name);
      M = await api('/api/map/approve', {path: P.path, name, hash: d.hash});
      renderMap();
    } else await api('/api/architecture/approve', {path: P.path, hash: W.waiting.find(w => w.kind === 'architecture').hash});
    W = await api('/api/work?path=' + encodeURIComponent(P.path));
    renderSide();
  } catch (e) { $('sideError').textContent = e.message; }
}
