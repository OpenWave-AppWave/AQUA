// The Overview, Specs and Agents tabs, and loading a project.
// A list entry as a chip. An object (a toolkit entry) shows its name and status,
// with everything else in the tooltip.
function chip(x) {
  if (!x || typeof x !== 'object') return `<span>${esc(x)}</span>`;
  const name = x.name || x.id || x.title || x.package || Object.values(x)[0];
  const more = Object.entries(x).filter(([k]) => !['name', 'id', 'title', 'status'].includes(k)).map(([k, v]) => k + ': ' + (typeof v === 'object' ? JSON.stringify(v) : v)).join('\n');
  return `<span title="${esc(more)}">${esc(name)}${x.status ? ` <small class="muted">· ${esc(x.status)}</small>` : ''}</span>`;
}

function overview() {
  const s = P.state;
  if (!s) return `<div class="card hero"><div class="logo" style="margin:0 auto 16px;width:44px;height:44px;font-size:20px">A</div><h2 style="justify-content:center;font-size:20px">AQUA is not set up here</h2><p class="muted">No <code>.aqua/state.json</code> in this folder.</p>
    <p>Existing code? AQUA surveys it, runs its checks safely and sets up Spec Kit, Ponytail and a queue of what is missing, on the branch <code>aqua/adapt</code>.</p>
    <div class="row"><button class="primary" data-send="/aqua adapt">Adapt this project</button><button data-send="/aqua">Start a new project here</button><button data-cmd="/aqua map ">Start from a process map</button></div></div>`;
  if (s.error) return `<div class="card err">${esc(s.error)}</div>`;
  const adapting = s.stages && s.stages.adapt && s.stages.adapt !== 'done' ? `<div class="card" style="margin-bottom:16px"><h2>Adapt in progress ${badge(s.stages.adapt)}</h2><button class="primary" data-send="/aqua adapt">Continue adapt</button></div>` : '';
  const pr = s.project || {}, st = s.stack || {}, items = st.items || {}, d = s.deploy || {}, f = s.features || {};
  const kv = o => '<dl>' + Object.entries(o || {}).filter(([, v]) => v !== '' && v != null && !(Array.isArray(v) && !v.length))
    .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${Array.isArray(v) ? '<div class="chips">' + v.map(chip).join('') + '</div>' : esc(typeof v === 'object' ? JSON.stringify(v) : v)}</dd>`).join('') + '</dl>';
  const feats = (title, rows) => rows && rows.length ? `<h3>${title}</h3><table><tr><th>Feature</th><th>Size</th><th>Spec</th><th>Branch</th></tr>` +
    rows.map(x => `<tr><td>${esc(x.title || x.id)}${title === 'Queue' ? `<div class="muted">${x.branch ? esc(stepNow({...x, steps: x.steps || {}})) : 'waiting'}</div>${bar(tasksOf(specOf(x)))}` : ''}</td><td>${esc([x.size, x.weight].filter(Boolean).join(' · '))}</td><td class="mono">${esc(x.spec)}</td><td class="mono">${esc(x.branch)}${x.pr ? ` <a href="${esc(x.pr)}" target="_blank" rel="noopener">PR</a>` : ''}</td></tr>`).join('') + '</table>' : '';
  const tk = s.toolkit || {};
  return `${adapting}<div class="card" id="linkCard" style="margin-bottom:16px">${linkCard()}</div><div class="grid">
    <div class="card"><h2>Project ${pr.type ? badge(pr.type) : ''}</h2>${kv({goal: pr.goal, problem: pr.problem, users: pr.users})}</div>
    <div class="card"><h2>Tech stack ${st.status ? badge(st.status) : ''}</h2>${kv(items)}${st.rationale ? `<h3>Why</h3><p>${esc(st.rationale)}</p>` : ''}</div>
    <div class="card"><h2>Deploy</h2>${kv({containerized: d.containerized, target: d.target, environments: d.environments})}<h3>Commands</h3>${kv(s.commands)}</div>
    <div class="card"><h2>Toolkit</h2>${kv(tk)}</div>
  </div>
  <div class="card" style="margin-top:16px"><h2>Stages</h2><div class="stages">${Object.entries(s.stages || {}).map(([k, v]) => `<div class="stage ${k === stageNow() ? 'now' : ''}"><div>${esc(k)}</div>${badge(v)}</div>`).join('')}</div></div>
  <div class="card" style="margin-top:16px"><h2>Features</h2>${feats('Queue', f.queue)}${feats('Done', (f.history || []).slice().reverse())}${!(f.queue || []).length && !(f.history || []).length ? '<p class="muted">No features yet.</p>' : ''}</div>
  ${(s.decisions || []).length ? `<div class="card" style="margin-top:16px"><h2>Decisions</h2><table><tr><th>Stage</th><th>Question</th><th>Answer</th><th>Date</th></tr>${s.decisions.slice().reverse().map(x => `<tr><td>${esc(x.stage)}</td><td>${esc(x.question)}</td><td>${esc(x.answer)}</td><td class="mono">${esc(x.date)}</td></tr>`).join('')}</table></div>` : ''}`;
}

let specSel = null;
function specs() {
  if (!P.specs.length) return '<p class="muted">No Spec Kit specs in <code>specs/</code> yet.</p>';
  const sp = P.specs.find(x => specSel && x.id === specSel[0]) || P.specs[P.specs.length - 1];
  const file = specSel && sp.files[specSel[1]] != null ? specSel[1] : Object.keys(sp.files).includes('spec.md') ? 'spec.md' : Object.keys(sp.files)[0];
  if (!$('specs').hidden) fresh.delete(sp.id + '/' + file);
  const news = (id, f) => [...fresh].some(k => f ? k === id + '/' + f : k.startsWith(id + '/')) ? '<i class="dot new" title="Changed since you looked"></i>' : '';
  return `<div class="split"><div class="list">${P.specs.map(x => `<button data-spec="${esc(x.id)}" aria-current="${x === sp}">${esc(x.id)}${news(x.id)}${bar(tasksOf(x))}</button>`).join('')}</div>
    <div><div class="pills">${Object.keys(sp.files).map(f => `<button data-spec="${esc(sp.id)}" data-file="${esc(f)}" ${f === file ? 'class="primary"' : ''}>${esc(f)}${news(sp.id, f)}</button>`).join('')}</div>${md(sp.files[file])}</div></div>`;
}

function agents() {
  const fromState = Object.fromEntries(((P.state || {}).agents || []).map(a => [a.name, a]));
  return `<div class="row" style="margin-bottom:16px"><button class="primary" data-agent-new>New agent</button><span class="muted">Files in <code>.claude/agents/</code>. Claude Code reads them at the start of a run.</span></div>
  <div class="grid">${P.agents.map(a => { const m = frontmatter(a.text), s = fromState[a.name] || {};
    return `<div class="card"><h2>${esc(m.name || a.name)} ${m.model ? badge(m.model) : ''}</h2>
      <p class="muted">${esc(m.description || s.role || '')}</p>
      ${m.tools ? `<h3>Tools</h3><div class="chips">${m.tools.split(',').map(t => `<span>${esc(t.trim())}</span>`).join('')}</div>` : ''}
      ${(s.skills || []).length ? `<h3>Skills</h3><div class="chips">${s.skills.map(t => `<span>${esc(t)}</span>`).join('')}</div>` : ''}
      <div class="row" style="margin-top:16px"><button class="primary sm" data-agent-run="${esc(a.name)}">Run task</button><button class="sm" data-agent-edit="${esc(a.name)}">Edit</button><span style="flex:1"></span><button class="danger ghost sm" data-agent-del="${esc(a.name)}">Delete</button></div></div>`; }).join('') || '<p class="muted">No agents yet. <code>/aqua agents</code> designs a team for this project.</p>'}</div>
  <div id="editor" hidden class="card" style="margin-top:16px"><h2>Edit agent</h2><input id="agentName" placeholder="agent-name"><textarea id="agentText" class="code" rows="18" style="margin-top:8px"></textarea>
    <div class="row" style="margin-top:8px"><button class="primary" id="agentSave">Save</button><button id="agentCancel">Cancel</button></div></div>`;
}

function title() {
  const s = P.state || {};
  $('title').textContent = (s.project && s.project.name) || P.path.split('/').pop();
  $('where').textContent = P.path;
}
const draws = {
  overview: () => { $('overview').innerHTML = overview(); drawLinks(); },
  specs: () => { $('specs').innerHTML = specs(); },
  agents: () => {
    // An open editor is the user's text: it moves into the new drawing as it is.
    const editor = $('editor'), mine = editor && !editor.hidden && editor.dataset.path === P.path ? editor : null, at = document.activeElement;
    $('agents').innerHTML = agents();
    if (mine) { $('editor').replaceWith(mine); if (mine.contains(at)) at.focus(); }
    agentChoice();
  },
};
function render() { title(); late.clear(); fresh.clear(); document.querySelectorAll('nav .news').forEach(b => b.classList.remove('news')); Object.values(draws).forEach(d => d()); }

function agentChoice() {
  const agent = $('agent').value;
  if ([...$('agent').options].slice(1).map(o => o.value).join() === P.agents.map(a => a.name).join()) return;
  $('agent').innerHTML = '<option value="">main agent</option>' + P.agents.map(a => `<option>${esc(a.name)}</option>`).join('');
  $('agent').value = P.agents.some(a => a.name === agent) ? agent : '';
}

let started = false;
async function load(path) {
  try {
    const next = await api('/api/project?path=' + encodeURIComponent(path));
    if (P && P.path !== next.path) Object.keys(kept).forEach(dropFiles);  // they were for the other project
    P = next;
    $('path').value = P.path;
    const recent = [P.path, ...JSON.parse(localStorage.aquaRecent || '[]').filter(x => x !== P.path)].slice(0, 8);
    localStorage.aquaRecent = JSON.stringify(recent);
    $('recent').innerHTML = recent.map(r => `<button data-open="${esc(r)}" title="${esc(r)}">${esc(r.split('/').pop())}</button>`).join('');
    history.replaceState(null, '', '?p=' + encodeURIComponent(P.path));
    render(); runs(); chats(); mapState();
    if (!started && !P.state) tab('overview');  // what to do with a folder AQUA does not know yet
    started = true;
    if (W && W.path !== P.path) { W = null; sideFlow = sideSpec = null; }
    if (localStorage.aquaTerm && ($('term').hidden || shownTerm && shownTerm.path !== P.path)) termOpen();
    LINKS = null; drawLinks(); loadLinks().catch(() => {});
    loadWork().catch(e => { $('sideBody').innerHTML = $('mapBody').innerHTML = `<div class="card err">${esc(e.message)}</div>`; });
    return true;
  } catch (e) { alertBox(e.message); return false; }
}
const alertBox = msg => { $('overview').innerHTML = `<div class="card err">${esc(msg)}</div>`; tab('overview'); };

function tab(name) {
  document.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === name));
  document.querySelectorAll('main section').forEach(s => s.hidden = s.id !== name);
  document.querySelector(`nav [data-tab="${name}"]`).classList.remove('news');
  if (name === 'specs' && P && fresh.size) draws.specs();  // what is open now counts as seen
  live();
}

