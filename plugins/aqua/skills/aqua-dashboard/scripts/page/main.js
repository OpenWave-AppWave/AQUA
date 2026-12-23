// Clicks, keys and the folder picker. Loaded last: it starts the page.
document.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b) return;
  const d = b.dataset;
  if (d.tab) tab(d.tab);
  else if (d.open) load(d.open);
  else if (d.send) { newRun(); send(d.send, {agent: ''}); }
  else if (d.cmd) { tab('claude'); $('prompt').value = d.cmd; $('prompt').focus(); }
  else if (d.agentCard) { const card = agentCard(d.agentCard); if (card) { for (let x = card; x; x = x.parentElement.closest('details')) x.open = true; card.scrollIntoView({block: 'start', behavior: 'smooth'}); } }
  else if (d.side) { side = d.side; renderSide(); $('sideBody').scrollTop = 0; }
  else if (d.flow) { sideFlow = d.flow; renderSide(); $('sideBody').scrollTop = 0; }
  else if (d.specfile) { sideSpec = d.specfile; renderSide(); $('sideBody').scrollTop = 0; }
  else if (d.wait) { const w = W.waiting[d.wait]; if (w.kind === 'map') { side = 'map'; sideFlow = w.name; } else { side = 'spec'; sideSpec = null; } renderSide(); $('sideBody').scrollTop = 0; }
  else if (d.approve) approveSide(d.approve);
  else if (d.say) { tab('claude'); $('prompt').value = d.say; $('prompt').focus(); }
  else if (d.change != null) {  // a design is a topic of its own: never in the middle of another conversation
    const draft = $('prompt').value.trim();
    newRun();
    $('prompt').value = d.change + (draft.startsWith('/') ? '' : draft);
    $('prompt').focus();
  }
  else if (d.full) { mapSel = d.full; mapMode = 'view'; renderMap(); tab('map'); }
  else if (b.id === 'sideToggle') b.setAttribute('aria-expanded', !$('work').classList.toggle('wide'));
  else if (d.map != null) {
    if (mapMode === 'edit' && mapEdit.text !== (mapDoc() || {}).text && !confirm('Drop your changes?')) return;
    mapSel = d.map; mapMode = 'view'; renderMap(); $('mapBody').scrollTop = 0;
    if (!d.map) $('mapPrompt').focus();
  }
  else if (d.mapDo) mapDo(d.mapDo);
  else if (d.spec) { specSel = [d.spec, d.file]; $('specs').innerHTML = specs(); }
  else if (d.answer) {
    const card = b.closest('.approval'), body = {id: current && current.id, request_id: card.dataset.req};
    if (d.answer === 'deny') Object.assign(body, {behavior: 'deny', message: card.querySelector('.why').value.trim()});
    else {
      body.behavior = 'allow';
      if (d.answer === 'always') body.always = true;
      if (d.answer === 'ask') {
        body.answers = {};
        for (const fs of card.querySelectorAll('fieldset.q')) {
          const picked = [...fs.querySelectorAll('input:checked')].map(x => x.value), other = fs.querySelector('.other').value.trim();
          if (other) picked.push(other);
          if (!picked.length) return fs.querySelector('input').focus();
          body.answers[fs.dataset.question] = picked.join(', ');
        }
      }
    }
    try { await api('/api/answer', body); runs(); } catch (err) { alert(err.message); }
  }
  else if (d.pick) pick(d.pick);
  else if (d.browse) browse(d.browse);
  else if (d.session || d.run) { await runs(); tab('claude'); openSession(d.session || d.run); }
  else if (d.agentRun) { tab('claude'); newRun(); $('agent').value = d.agentRun; $('prompt').focus(); }
  else if (d.agentEdit != null || d.agentNew != null) {
    const a = P.agents.find(x => x.name === d.agentEdit);
    $('editor').hidden = false; $('editor').dataset.path = P.path; $('agentName').value = a ? a.name : ''; $('agentName').disabled = !!a;
    $('agentText').value = a ? a.text : '---\nname: new-agent\ndescription: What it does and when to use it.\ntools: Read, Grep, Glob\n---\n\nYou are …\n';
    $('editor').scrollIntoView({behavior: 'smooth'});
  }
  else if (d.agentDel) {
    if (!confirm('Delete agent ' + d.agentDel + '?')) return;
    try {
      await api('/api/agent', {path: P.path, name: d.agentDel, delete: true});
      if ($('agentName').value === d.agentDel) $('editor').hidden = true;
      load(P.path);
    } catch (err) { alert(err.message); }
  }
  else if (b.id === 'agentSave') { try { await api('/api/agent', {path: P.path, name: $('agentName').value.trim(), text: $('agentText').value}); $('editor').hidden = true; load(P.path); } catch (err) { alert(err.message); } }
  else if (b.id === 'agentCancel') $('editor').hidden = true;
});
document.addEventListener('click', e => {
  const m = e.target.closest('.mmd');
  if (m && m.querySelector('svg')) { $('zoom').innerHTML = m.innerHTML; $('zoom').showModal(); }
});
$('zoom').onclick = () => $('zoom').close();
$('mapSend').onclick = () => mapAsk($('mapPrompt').value);
$('mapFromCode').onclick = () => mapAsk('from code');
$('mapPrompt').onkeydown = e => { if (enter(e)) mapAsk($('mapPrompt').value); };
let previewing = 0;
$('mapBody').addEventListener('input', e => {
  if (e.target.id !== 'mapText') return;
  mapEdit.text = e.target.value;
  clearTimeout(previewing);
  previewing = setTimeout(() => { if ($('mapPreview')) $('mapPreview').innerHTML = md(mapEdit.text); }, 400);
});
$('open').onclick = () => load($('path').value);
$('path').onkeydown = e => { if (e.key === 'Enter') load($('path').value); };
$('theme').onclick = () => theme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
$('reload').onclick = () => load(P.path);
$('adapt').onclick = async () => { if (await load($('path').value)) { newRun(); send('/aqua adapt', {agent: ''}); } };
$('send').onclick = () => send($('prompt').value, {typed: true});
// Enter sends, as in Claude Code. Not while an input method is still composing a character.
const enter = e => e.key === 'Enter' && !e.shiftKey && !e.isComposing && !e.preventDefault();
$('prompt').onkeydown = e => { if (suggestKey(e)) return; if (enter(e)) send($('prompt').value, {typed: true}); };
$('newRun').onclick = () => { newRun(); $('prompt').focus(); };
$('stop').onclick = () => current && api('/api/stop', {id: current.id}).then(runs);
// Folder picker: browse the disk through the server and pick a folder, no typing.
// ponytail: breadcrumbs split on '/', so Windows paths show as one crumb; Up and the list still work.
let pickFor = null, pickAt = '';
async function browse(path) {
  try {
    const r = await api('/api/dirs?path=' + encodeURIComponent(path));
    pickAt = r.path;
    const parts = r.path.split('/').filter(Boolean);
    $('crumbs').innerHTML = '<button data-browse="/">/</button>' + parts.map((p, i) => `<button data-browse="${esc('/' + parts.slice(0, i + 1).join('/'))}">${esc(p)}</button>`).join('<span>/</span>');
    $('pkList').innerHTML = r.dirs.map(d => `<button data-browse="${esc(r.path.replace(/\/$/, '') + '/' + d.name)}">${FOLDER}${esc(d.name)}${d.aqua ? '<span class="badge ok">AQUA</span>' : ''}</button>`).join('') || '<p class="muted" style="padding:8px">No folders here.</p>';
    $('pkUp').disabled = r.parent === r.path;
    $('pkUp').dataset.browse = r.parent; $('pkHome').dataset.browse = r.home;
    $('pkList').scrollTop = 0;
  } catch (e) { $('pkList').innerHTML = `<p class="err" style="padding:8px">${esc(e.message)}</p>`; }
}
function pick(target) {
  pickFor = target;
  const now = $(target).value.trim() || (P && P.path) || '';
  $('pickerTitle').textContent = target === 'newPath' ? 'Where to create the new project' : 'Choose a project folder';
  $('pkNew').hidden = target !== 'newPath'; $('pkName').value = '';
  $('picker').showModal();
  browse(target === 'newPath' && now ? now.replace(/\/[^/]*$/, '') || '/' : now || '~');
}
$('pkChoose').onclick = () => {
  const name = $('pkName').value.trim().replace(/[\/]/g, '-'), path = pickAt.replace(/\/$/, '') + (name ? '/' + name : '');
  $('picker').close();
  $(pickFor).value = path;
  if (pickFor === 'path') load(path);
  else if (!name) { $('newPath').value = path + '/'; $('newPath').focus(); }
  else $('newIdea').focus();
};
$('pkCancel').onclick = () => $('picker').close();

$('create').onclick = async () => {
  const path = $('newPath').value.trim(); if (!path) return $('newPath').focus();
  await send('/aqua ' + ($('newIdea').value.trim() || 'start a new project'), {path, create: true, agent: ''});
  load(path);
};

$('recent').innerHTML = JSON.parse(localStorage.aquaRecent || '[]').map(r => `<button data-open="${esc(r)}" title="${esc(r)}">${esc(r.split('/').pop())}</button>`).join('');
load(new URLSearchParams(location.search).get('p') || '');
