// Subagents: each has a card in the chat, where it was started, with everything it
// says and does inside. The Agents tab beside the chat lists them.
const agentCard = id => id && document.querySelector(`#out .agent[data-call="${CSS.escape(id)}"]`);
const STATE = {running: 'warn', done: 'ok', failed: 'bad', stopped: 'bad', ended: ''};

function agentCall(c) {
  const i = c.input || {}, name = i.subagent_type || i.name || 'agent';
  return `<details class="call agent" data-call="${esc(c.id)}" data-state="running" data-steps="0" data-started="${Date.now()}" data-name="${esc(name)}" data-about="${esc(i.description || '')}">
    <summary><b>${esc(name)}</b><span class="what">${esc(i.description || '')}</span><span class="badge warn">running</span><span class="now"></span></summary>
    <details class="task"><summary>What it was asked</summary><div class="ask">${md(i.prompt)}</div></details><div class="log"></div></details>`;
}

let agentsDue = false;
function agentsChanged() {  // many events come at once; the list is drawn once for all of them
  if (agentsDue) return;
  agentsDue = true;
  setTimeout(() => {
    agentsDue = false;
    $('agentCount').textContent = document.querySelectorAll('#out .agent[data-state="running"]').length || '';
    if (side === 'agents') renderSide();
  }, 150);
}

function agentState(card, state, note) {
  if (!card || !(state in STATE)) return;
  card.dataset.state = state;
  const b = card.querySelector('summary > .badge');
  b.className = 'badge ' + STATE[state]; b.textContent = state;
  if (state !== 'running' || note) agentNow(card, note || '');
  agentsChanged();
}

function agentNow(card, text) {
  card.dataset.now = text.replace(/\s+/g, ' ').trim().slice(0, 160);
  card.querySelector('summary > .now').textContent = card.dataset.now;
}

// A message from inside an agent. Drawn like the chat itself, in the agent's own log.
function agentSays(card, ev) {
  const log = card.querySelector(':scope > .log'), end = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
  const add = (cls, html) => { const d = document.createElement('div'); d.className = 'ev ' + cls; d.innerHTML = html; log.appendChild(d); };
  const parts = typeof ev.message.content === 'string' ? [{type: 'text', text: ev.message.content}] : ev.message.content || [];
  for (const c of parts) {
    if (ev.type === 'user') { if (c.type === 'tool_result') toolResult(c, add, log); continue; }
    if (c.type === 'text' && c.text.trim()) { add('', md(c.text)); agentNow(card, c.text); }
    else if (c.type === 'tool_use') {
      add('', toolCall(c));
      const last = log.lastElementChild.querySelector('.what');
      agentNow(card, c.name + ' ' + (last ? last.textContent : ''));
      card.dataset.steps = +card.dataset.steps + 1;
    }
  }
  while (log.children.length > 300) log.firstChild.remove();
  if (end) log.scrollTop = log.scrollHeight;
  agentsChanged();
}

// What Claude Code says about its tasks. Says whether the event was one.
function agentEvent(ev) {
  if (!String(ev.subtype || '').startsWith('task_')) return false;
  const card = agentCard(ev.tool_use_id);
  if (!card) return true;
  if (ev.subtype === 'task_started') { if (ev.is_backgrounded) card.dataset.background = '1'; }
  else if (ev.subtype === 'task_progress') { if (ev.summary || ev.description) agentNow(card, ev.summary || ev.description); agentsChanged(); }
  else if (ev.subtype === 'task_notification') agentState(card, {completed: 'done', failed: 'failed', stopped: 'stopped', killed: 'stopped'}[ev.status] || 'done');
  return true;
}

// The answer to the call. For an agent in the background it only says that it began.
function agentAnswer(card, c, text) {
  if (!c.is_error && (card.dataset.background || /^\s*Async agent launched/i.test(text))) { card.dataset.background = '1'; return; }
  agentState(card, c.is_error ? 'failed' : 'done');
  if (text.trim()) card.querySelector(':scope > .log').insertAdjacentHTML('beforeend', `<div class="ev answer"><h3>Its answer</h3>${md(text)}</div>`);
}

const agentsStop = (state = 'stopped') => document.querySelectorAll('#out .agent[data-state="running"]').forEach(x => agentState(x, state));

// A chat from the history does not carry what its agents did: read it when a card is opened.
async function agentHistory(card) {
  if (!current || current.id || !current.session) return;
  const all = await api('/api/subagents?path=' + encodeURIComponent(current.path) + '&id=' + encodeURIComponent(current.session));
  const asked = (card.dataset.prompt || '').trim(), mine = asked && all.find(a => a.prompt.trim() === asked), log = card.querySelector(':scope > .log');
  if (!mine || log.dataset.read === String(mine.events.length)) return;
  const answer = log.querySelector('.answer');
  log.innerHTML = ''; log.dataset.read = mine.events.length; card.dataset.steps = 0;
  mine.events.forEach(e => agentSays(card, e));
  if (answer) log.appendChild(answer);
  if (card.dataset.state !== 'running') agentNow(card, '');
}
document.addEventListener('toggle', e => { if (e.target.matches && e.target.matches('.agent') && e.target.open) agentHistory(e.target).catch(() => {}); }, true);
setInterval(() => document.querySelectorAll('#out .agent[open][data-state="running"]').forEach(x => agentHistory(x).catch(() => {})), 3000);

function sideAgents() {
  const all = [...document.querySelectorAll('#out .agent')];
  if (!all.length) return '<p class="muted">No agents have worked in this session yet. Claude starts them itself when work can run side by side.</p>';
  const order = {running: 0};
  return '<div class="list">' + all.sort((a, b) => (order[a.dataset.state] ?? 1) - (order[b.dataset.state] ?? 1)).map(x => { const d = x.dataset;
    return `<button data-agent-card="${esc(d.call)}"><div><b>${esc(d.name)}</b> ${esc(d.about)}</div><span class="muted"><span class="badge ${STATE[d.state]}">${esc(d.state)}</span>${+d.steps ? d.steps + ' steps' : ''}</span>${d.now ? `<span class="muted now">${esc(d.now)}</span>` : ''}</button>`; }).join('') + '</div>';
}
