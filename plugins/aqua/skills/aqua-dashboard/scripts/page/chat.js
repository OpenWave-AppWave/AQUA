// The chat: Claude Code runs started here, and the folder's other chats.
let runList = [], chatList = [];
// One turn at a time in a session: while it runs, Send waits.
const busy = () => !!(current && current.id && runList.some(r => r.id === current.id && r.status === 'running'));
function syncSend() {
  $('send').disabled = sending || busy();
  $('send').title = busy() ? 'Claude is still working. Wait, or press Stop.' : '';
}
async function runs() {
  runList = (await api('/api/runs')).filter(r => !P || r.path === P.path);
  $('stop').hidden = !busy();
  syncSend();
  sessions();
  return runList;
}
async function chats() {  // both lists, so a run whose session has only now got its id is not shown twice
  chatList = await api('/api/chats?path=' + encodeURIComponent(P.path));
  await runs();
}

// Every message sent from this page is a run, and Claude Code keeps the whole
// conversation as one chat. Here one conversation is one entry, whatever it is made of.
function conversations() {
  const moved = {}, all = new Map();
  for (const r of runList) if (r.resume && r.session && r.resume !== r.session) moved[r.resume] = r.session;  // continued under a new id
  const last = id => { for (let n = 0; moved[id] && n < 100; n++) id = moved[id]; return id; };
  const at = key => all.get(key) || all.set(key, {key, runs: [], chat: null, updated: 0}).get(key);
  for (const r of runList) { const g = at(last(r.session) || r.id); g.runs.push(r); g.updated = Math.max(g.updated, r.ended || r.started); }
  for (const c of chatList) { const g = at(last(c.id)); if (!g.chat || c.id === g.key) g.chat = c; g.updated = Math.max(g.updated, c.updated); }
  return [...all.values()].sort((x, y) => y.updated - x.updated);
}
const keyOf = c => c && ((runList.find(r => r.id === c.id) || c).session || c.id);

function sessions() {
  const list = conversations(), now = keyOf(current);
  $('sessions').innerHTML = list.map(g => {
    const r = g.runs[g.runs.length - 1], name = (g.chat && g.chat.title) || (g.runs[0] || {prompt: g.key.slice(0, 8)}).prompt;
    const state = r && r.status === 'running' ? (r.waiting ? '<span class="badge warn">needs you</span>' : '<span class="badge warn">running</span>')
      : isLive(g.key) ? '<span class="badge ok">live</span>' : r && r.status !== 'done' ? badge(r.status) : '';
    return `<button data-session="${esc(g.key)}" aria-current="${g.key === now || g.runs.some(x => current && x.id === current.id)}"><div>${esc(name.split(/\s*Attached files, read them/)[0].slice(0, 80))}</div><span class="muted mono">${state}${r && r.agent ? esc(r.agent) + ' · ' : ''}${new Date(g.updated * 1000).toLocaleString([], {dateStyle: 'short', timeStyle: 'short'})}</span></button>`;
  }).join('') || '<p class="muted" style="padding:0 8px">No sessions in this folder yet.</p>';
}

// A chat whose file changed in the last minute, and not by a run from this page,
// is taken to be running somewhere else (the terminal, VS Code).
// ponytail: a guess from the file's age, nothing tells us more.
const LIVE = 60;
const isLive = id => {
  const c = chatList.find(x => x.id === id), mine = runList.filter(r => r.session === id);
  return !!c && Date.now() / 1000 - c.updated < LIVE && !mine.some(r => r.status === 'running' || c.updated <= (r.ended || 0) + 5);
};

// Opens a conversation. One that is running here goes on where it is: what was
// said before the run comes from its chat, the rest from the run itself.
async function openSession(key) {
  const g = conversations().find(x => x.key === key || x.runs.some(r => r.id === key));
  if (!g) return;
  const run = g.runs[g.runs.length - 1];
  if (run && run.status === 'running') { if (g.chat) await openChat(g.chat.id, run.started); watch(run, !!g.chat); }
  else if (g.chat) await openChat(g.chat.id);
  else watch(run);
}

// A chat from Claude Code's history: shown, followed while it grows, and the
// next message continues it.
async function openChat(id, until) {
  const said = await api('/api/chat?path=' + encodeURIComponent(P.path) + '&id=' + encodeURIComponent(id)), next = said.next;
  const events = until ? said.events.filter(e => e.at && Date.parse(e.at) / 1000 < until) : said.events;
  if (source) source.close();
  current = {path: P.path, session: id, next};
  openTools = new Map();
  $('out').innerHTML = events.length > 300 ? `<div class="ev end">${events.length - 300} earlier messages not shown</div>` : '';
  events.forEach((ev, i) => i >= events.length - 300 ? draw(ev, true) : track(ev));
  if (!isLive(id)) agentsStop('ended');  // the history does not say how
  agentsChanged();
  $('out').scrollTop = $('out').scrollHeight;
  waitingHint();
  $('sessionHint').textContent = isLive(id) ? 'Live: following this chat' : 'Continues this chat';
  runs(); chats();
}

let ticks = 0;
async function follow() {
  if (!P || $('claude').hidden) return;
  if (ticks++ % 5 === 0) await chats();
  const c = current;
  if (!c || c.id || !c.session) return;
  const {events, next} = await api('/api/chat?path=' + encodeURIComponent(c.path) + '&id=' + encodeURIComponent(c.session) + '&from=' + c.next);
  if (current !== c) return;  // another chat or run was opened meanwhile
  c.next = next;
  events.forEach(ev => draw(ev, true));
  waitingHint();
  $('sessionHint').textContent = isLive(c.session) ? 'Live: following this chat' : 'Continues this chat';
}
let following = false;  // one read at a time, so nothing is shown twice
setInterval(() => { if (!following) { following = true; follow().catch(() => {}).finally(() => following = false); } }, 1000);  // only new bytes are read, so this is cheap

// What the user typed, without the context Claude Code adds around it.
function userText(t) {
  const cmd = t.match(/<command-name>([\s\S]*?)<\/command-name>/);
  if (cmd) { const args = t.match(/<command-args>([\s\S]*?)<\/command-args>/); return (cmd[1] + ' ' + (args ? args[1] : '')).trim(); }
  return t.replace(/<([\w-]+)>[\s\S]*?<\/\1>/g, '').trim();
}

// Questions from AskUserQuestion. With `req` they can be answered, without it they are shown.
function questions(qs, req) {
  if (typeof qs === 'string') try { qs = JSON.parse(qs); } catch { qs = []; }  // models sometimes send the list as JSON text
  if (!Array.isArray(qs)) qs = [];
  return qs.map((q, i) => `<fieldset class="q" data-question="${esc(q.question)}"><legend>${q.header ? `<span class="badge">${esc(q.header)}</span> ` : ''}${esc(q.question)}</legend>
    ${(q.options || []).map(o => `<label class="opt"><input type="${q.multiSelect ? 'checkbox' : 'radio'}" name="${esc(req || 'shown')}-${i}" value="${esc(o.label)}" ${req ? '' : 'disabled'}><span><b>${esc(o.label)}</b>${o.description ? `<br><span class="muted">${esc(o.description)}</span>` : ''}</span></label>`).join('')}
    ${req ? '<input class="other" placeholder="Other answer…">' : ''}</fieldset>`).join('');
}

// What a tool is about to do. All of its input, in full: the user allows all of it.
function toolBody(name, input) {
  return Object.entries(input || {}).map(([key, value]) => {
    if (name === 'ExitPlanMode' && key === 'plan') return md(value);
    return `<div class="muted">${esc(key)}</div><pre>${esc(typeof value === 'string' ? value : JSON.stringify(value, null, 2))}</pre>`;
  }).join('');
}

// What "Always allow" would allow, in words.
function rulesOf(list) {
  return (Array.isArray(list) ? list : []).map(s => s.rules ? s.rules.map(r => r.toolName + (r.ruleContent ? `(${r.ruleContent})` : '')).join(', ')
    : s.directories ? 'folder ' + s.directories.join(', ') : s.mode ? 'mode ' + s.mode : '').filter(Boolean).join('; ');
}

// A permission request or a question from a run started here: answered on the page.
function approval(ev) {
  const r = ev.request, ask = r.tool_name === 'AskUserQuestion', always = rulesOf(r.permission_suggestions), d = document.createElement('div');
  d.className = 'ev approval'; d.id = 'req-' + ev.request_id; d.dataset.req = ev.request_id;
  d.innerHTML = (ask ? '<div class="head">Claude asks</div>' + questions((r.input || {}).questions || [], ev.request_id)
      : `<div class="head">Allow <code>${esc(r.display_name || r.tool_name)}</code>?</div>${r.description ? `<div class="muted">${esc(r.description)}</div>` : ''}${toolBody(r.tool_name, r.input)}`)
    + `<div class="row actions">${ask ? '<button class="primary sm" data-answer="ask">Answer</button>' : '<button class="primary sm" data-answer="allow">Allow</button>' + (always ? `<button class="sm" data-answer="always" title="${esc(always)}">Always allow</button>` : '')}
      <input class="why" placeholder="${ask ? 'Or tell Claude something else' : 'Why not, or what to do instead (optional)'}"><button class="danger sm" data-answer="deny">${ask ? 'Skip' : 'Deny'}</button></div>`;
  $('out').appendChild(d);
  $('out').scrollTop = $('out').scrollHeight;
  // The card, not a button: Space or Enter meant for the page must not allow anything.
  d.tabIndex = -1;
  if (!$('claude').hidden && document.activeElement === document.body) d.focus({preventScroll: true});
  runs();
}

// Nobody waits for an answer any more: the run ended or claude took the question back.
function withdrawn(card) {
  if (!card || card.classList.contains('done')) return;
  card.classList.add('done');
  card.querySelectorAll('input, button').forEach(x => x.disabled = true);
  card.querySelector('.actions').innerHTML = '<span class="badge">No longer waiting</span>';
  runs();
}

function answered(ev) {
  const d = $('req-' + ev.request_id);
  if (!d) return;
  d.classList.add('done');
  d.querySelectorAll('input, button').forEach(x => x.disabled = true);
  const a = Object.values(ev.answers || {});
  runs();
  d.querySelector('.actions').innerHTML = ev.behavior === 'allow' ? `<span class="badge ok">${a.length ? 'Answered: ' + esc(a.join('; ')) : 'Allowed'}</span>` : '<span class="badge bad">Denied</span>';
}

// Older messages of a long chat are not drawn, but their tool calls still count.
function track(ev) {
  for (const c of Array.isArray(ev.message && ev.message.content) ? ev.message.content : [])
    if (c.type === 'tool_use') openTools.set(c.id, c.name); else if (c.type === 'tool_result') openTools.delete(c.tool_use_id);
}

// Tools a chat called that have no result yet. In a live chat from VS Code or the
// terminal that means a tool is running, or the chat waits for the user there.
let openTools = new Map();
function waitingHint() {
  if ($('waiting')) $('waiting').remove();
  if (!current || current.id || !isLive(current.session) || !openTools.size) return;
  const asks = [...openTools.values()].includes('AskUserQuestion'), d = document.createElement('div');
  d.id = 'waiting'; d.className = 'ev waiting';
  d.textContent = asks ? '⏳ Claude asked a question. Answer it in the window where this chat runs (VS Code or the terminal).'
    : '⏳ Waiting: a tool is running, or it needs your approval in the window where this chat runs.';
  $('out').appendChild(d);
}

const inProject = p => String(p || '').startsWith(P.path + '/') ? p.slice(P.path.length + 1) : String(p || '');

// A tool call in one line, with what it did inside. An edit shows its diff.
function toolCall(c) {
  const i = c.input || {}, lines = s => String(s ?? '').split('\n');
  let name = c.name, what = '', extra = '', body = '';
  if (i.file_path || i.notebook_path) what = inProject(i.file_path || i.notebook_path);
  if (c.name === 'Edit' || c.name === 'MultiEdit') {
    const edits = i.edits || [i], old = edits.flatMap(e => lines(e.old_string)), now = edits.flatMap(e => lines(e.new_string));
    extra = count(now.length, old.length);
    body = diffHtml(edits.map(e => (edits.length > 1 ? '@@\n' : '') + lines(e.old_string).map(l => '-' + l).join('\n') + '\n' + lines(e.new_string).map(l => '+' + l).join('\n')).join('\n'));
  } else if (c.name === 'Write') { extra = count(lines(i.content).length, 0); body = diffHtml(lines(i.content).slice(0, 400).map(l => '+' + l).join('\n')); }
  else if (c.name === 'Bash') { what = i.description || i.command || ''; body = `<pre>$ ${esc(i.command)}</pre>`; }
  else if (c.name === 'Agent' || c.name === 'Task') return agentCall(c);
  else if (c.name === 'Skill') what = [i.skill, i.args].filter(Boolean).join(' ');
  else if (!what) { what = i.pattern || i.query || i.url || i.path || ''; if (!what) what = JSON.stringify(i).slice(0, 200); }
  return `<details class="call" data-call="${esc(c.id)}"><summary><b>${esc(name)}</b><span class="what" title="${esc(what)}">${esc(what)}</span>${extra}</summary>${body}</details>`;
}

// What the tool answered goes into its call. A failure is marked on the outside.
function toolResult(c, add, box = $('out')) {
  const text = (typeof c.content === 'string' ? c.content : (c.content || []).map(x => x.type === 'text' ? x.text : '[' + x.type + ']').join('\n')).slice(0, 4000);
  const call = box.querySelector(`[data-call="${CSS.escape(c.tool_use_id || '')}"]`);
  if (!call) return add('result', esc(text));
  if (call.matches('.agent')) return agentAnswer(call, c, text);
  if (c.is_error) { call.classList.add('failed'); call.querySelector('summary').insertAdjacentHTML('beforeend', '<span class="badge bad">failed</span>'); }
  // An edit's own answer only repeats the edit.
  if (text.trim() && (c.is_error || !call.querySelector('.diff'))) call.insertAdjacentHTML('beforeend', `<pre>${esc(text)}</pre>`);
}

// One message that cannot be drawn must not cut off the rest of the chat.
function draw(ev, fromChat) {
  try { show(ev, fromChat); }
  catch (e) { const d = document.createElement('div'); d.className = 'ev raw'; d.textContent = 'Could not show a message: ' + e.message; $('out').appendChild(d); }
}

function show(ev, fromChat) {
  const out = $('out'), low = out.scrollHeight - out.scrollTop - out.clientHeight < 120, add = (cls, html) => { const d = document.createElement('div'); d.className = 'ev ' + cls; d.innerHTML = html; out.appendChild(d); };
  if (ev.parent_tool_use_id) { const card = agentCard(ev.parent_tool_use_id); if (card && ev.message) agentSays(card, ev); return; }
  if (agentEvent(ev)) return;
  // Text as it is generated (runs started here). The whole message replaces it when it arrives.
  if (ev.type === 'stream_event') {
    const e = ev.event || {};
    if (e.type === 'content_block_delta' && e.delta && e.delta.type === 'text_delta') {
      let d = $('partial');
      if (!d) { d = document.createElement('div'); d.id = 'partial'; d.className = 'ev partial'; out.appendChild(d); }
      d.textContent += e.delta.text;
      if (low) out.scrollTop = out.scrollHeight;
    }
    return;
  }
  if (ev.type === 'control_request' && ev.request && ev.request.subtype === 'can_use_tool') return approval(ev);
  if (ev.type === 'control_answered') return answered(ev);
  if (ev.type === 'control_cancel_request') return withdrawn($('req-' + ev.request_id));
  if (ev.type === 'assistant' && $('partial')) $('partial').remove();
  if (ev.type === 'system' && ev.subtype === 'init') runs();
  if (ev.type === 'system' && ev.subtype === 'init') add('end', `Session ${esc(ev.session_id)} · ${esc(ev.model || '')}`);
  else if (ev.type === 'assistant') for (const c of ev.message.content || []) {
    if (c.type === 'text') add('', md(c.text));
    else if (c.type === 'tool_use') {
      if (fromChat) openTools.set(c.id, c.name);
      if (c.name === 'AskUserQuestion') { if (fromChat) add('approval done', '<div class="head">Claude asked</div>' + questions((c.input || {}).questions || [])); }  // in a run, its card comes with the request
      else {
        add('', toolCall(c));
        const card = agentCard(c.id);
        if (card) { card.dataset.prompt = (c.input || {}).prompt || ''; agentsChanged(); }
      }
    }
  }
  else if (ev.type === 'user') for (const c of typeof ev.message.content === 'string' ? [{type: 'text', text: ev.message.content}] : ev.message.content || []) {
    if (c.type === 'text' && fromChat) { const t = userText(c.text); if (t) add('user', said(t)); }
    else if (c.type === 'tool_result') {
      openTools.delete(c.tool_use_id);
      toolResult(c, add);
    }
  }
  else if (ev.type === 'result') add('end', `${ev.is_error ? '<span class="err">error</span> · ' : ''}${ev.num_turns || 0} turns · ${((ev.duration_ms || 0) / 1000).toFixed(1)}s${ev.total_cost_usd != null ? ' · $' + ev.total_cost_usd.toFixed(3) : ''}${document.querySelector('#out .agent[data-state="running"]') ? ' · agents still working' : ''}`);
  if (low) out.scrollTop = out.scrollHeight;  // not while the user reads further up
}

const EMPTY = $('out').innerHTML;
function newRun() {
  if (source) source.close();
  current = null;
  $('out').innerHTML = EMPTY;
  $('sessionHint').textContent = 'New session';
  agentsChanged();
  runs(); chats();
}

// keep: a run that continues the one on screen, so its output is appended.
function watch(run, keep) {
  if (source) source.close();
  current = run;
  $('sessionHint').textContent = 'Continues this session';
  if (keep) $('out').insertAdjacentHTML('beforeend', `<div class="ev user">${said(run.prompt)}</div>`);
  else $('out').innerHTML = `<div class="ev user">${said(run.prompt)}</div>`;
  $('out').scrollTop = $('out').scrollHeight;
  agentsChanged();
  source = new EventSource('/api/stream?id=' + run.id);
  source.onmessage = e => {
    let ev;
    try { ev = JSON.parse(e.data); } catch { const d = document.createElement('div'); d.className = 'ev raw'; d.textContent = e.data; $('out').appendChild(d); return; }
    draw(ev);
  };
  source.addEventListener('end', e => { source.close(); agentsStop(); document.querySelectorAll('#out .approval:not(.done)').forEach(withdrawn); const d = document.createElement('div'); d.className = 'ev end'; d.textContent = 'Run ' + e.data + '.'; $('out').appendChild(d); runs(); load(P.path); });
  runs();
}

// These stay chosen for the next visit.
const choices = () => ({mode: $('mode').value, model: $('model').value, effort: $('effort').value});
// Another model, by its full name. Kept in the list for the next time.
function addModel(name) {
  if (![...$('model').options].some(o => o.value === name)) $('exact').append(new Option(name, name));
  $('model').value = name;
}
if (!['', '+'].includes(localStorage['aqua-model'] || '')) addModel(localStorage['aqua-model']);
let lastModel = localStorage['aqua-model'] || '';
$('model').addEventListener('change', () => {
  if ($('model').value === '+') {
    const name = (prompt('Full model name, for example claude-opus-5-5') || '').trim();
    if (name) addModel(name); else $('model').value = lastModel;
  }
  lastModel = $('model').value;
});
for (const [id, first] of [['mode', 'acceptEdits'], ['model', ''], ['effort', '']]) {
  $(id).value = localStorage['aqua-' + id] || first;
  if ($(id).selectedIndex < 0) $(id).value = first;  // a remembered choice the page no longer offers
  $(id).onchange = () => { localStorage['aqua-' + id] = $(id).value; };
}

let sending = false;
async function send(prompt, opts = {}) {
  if (sending) return;
  sending = true;  // a large file takes a moment, and Enter twice must not send twice
  $('send').disabled = true;
  try { await sendNow((prompt || '').trim(), opts); } finally { sending = false; syncSend(); }
}

// opts.typed: from the message box, so with the files added there.
async function sendNow(prompt, opts) {
  if (!prompt && !(opts.typed && kept.prompt.length)) return;
  let sid = '', after = '';
  if (current && current.path === (opts.path || P.path) && !opts.create) {
    const run = current.id ? (await api('/api/runs')).find(r => r.id === current.id) || {} : null;
    if (run && run.status === 'running') return runs();  // the text stays in the box
    sid = run ? run.session || '' : current.session;
    after = current.id || '';
  }
  if (sid && !current.id && isLive(sid) && !confirm('This chat is still running in another Claude Code window. Writing to it from here at the same time can mix up both. Send anyway?')) return;
  try {
    const files = opts.typed ? await filesOf('prompt') : [];
    const run = await api('/api/run', {path: opts.path || P.path, prompt, files, ...choices(), agent: opts.agent ?? $('agent').value,
      resume: sid, after, create: !!opts.create});
    $('prompt').value = '';
    if (opts.typed) dropFiles('prompt');
    tab('claude'); watch(run, !!sid);
  } catch (e) { $('out').insertAdjacentHTML('beforeend', `<div class="ev err">${esc(e.message)}</div>`); tab('claude'); }
}

