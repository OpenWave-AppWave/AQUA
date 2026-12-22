// GitHub, Jira and Figma in one line each: where things stand and the one next
// step. A step is written into the chat box, and the user sends it.
let LINKS = null;
const MARK = {ok: 'ok', warn: 'warn', bad: 'bad'};

function linkRows() {
  const g = LINKS.github, t = LINKS.tracker, f = LINKS.figma, rows = [];
  const row = (name, tone, text, url, step, say) => rows.push({name, tone, text, url, step, say});
  if (g.state === 'pr') {
    const p = g.pr, bad = p.checks === 'fail', asked = p.review === 'changes requested', open = p.state === 'open' || p.state === 'draft';
    row('GitHub', !open ? 'ok' : bad || asked ? 'bad' : p.checks === 'running' ? 'warn' : 'ok',
      `PR #${p.number} ${p.state}` + (open ? {fail: ', checks failed', running: ', checks running', pass: ', checks passed', none: ''}[p.checks] + (p.review ? ', ' + p.review : '') : ''), p.url,
      open && bad ? 'Fix checks' : open && asked ? 'Address review' : '',
      bad ? `Find out why the checks of pull request #${p.number} fail and fix the cause.` : `Go through the review comments on pull request #${p.number}, tell me what you suggest for each, then fix what I agree to.`);
  } else if (g.state === 'no pr') row('GitHub', '', 'No pull request for this branch', g.url, W && W.item ? 'Open one' : '', 'Open a pull request for this branch.');
  else if (g.state === 'no remote') row('GitHub', '', 'Not on GitHub yet', '', 'Connect', 'Create a private GitHub repository for this project and push it.');
  else if (g.state === 'signed out') row('GitHub', 'warn', 'Sign in: run gh auth login in a terminal', g.url);
  else if (g.state === 'no gh') row('GitHub', '', 'Install GitHub\'s gh to see pull requests', g.url);
  else row('GitHub', '', g.state === 'other host' ? 'The code is on another host' : 'GitHub did not answer', g.url);
  const name = t.type === 'trello' ? 'Trello' : 'Jira';
  if (t.type === 'none') row('Jira', '', 'Not connected', '', 'Connect', '/aqua-tracker setup');
  else row(name, 'ok', t.key ? `${t.key} is this feature` : `Connected${t.project ? ' to ' + t.project : ''}`);
  if (f.on) row('Figma', 'ok', 'Screens are built from the design', f.url, 'Refresh', '/aqua-figma refresh');
  else row('Figma', '', 'Not connected', '', 'Connect', '/aqua figma ');
  return rows;
}

const outside = u => /^https:\/\//.test(u || '');

// Beside the chat: only what is connected, each a small link.
function linkChips() {
  if (!LINKS) return '';
  return linkRows().filter(r => r.tone || r.url).map(r => {
    const inside = `${r.tone ? `<i class="dot ${MARK[r.tone]}"></i>` : ''}<b>${r.name}</b> ${esc(r.text)}`;
    return (outside(r.url) ? `<a class="link" href="${esc(r.url)}" target="_blank" rel="noopener">${inside}</a>` : `<span class="link">${inside}</span>`)
      + (r.step && r.tone === 'bad' ? `<button class="sm" data-say="${esc(r.say)}">${r.step}</button>` : '');
  }).join('');
}

// On the Overview: all three, with what to do next.
function linkCard() {
  if (!LINKS) return '';
  return '<h2>Connections</h2>' + linkRows().map(r => `<div class="linkrow"><i class="dot ${MARK[r.tone] || ''}"></i><b>${r.name}</b><span>${esc(r.text)}</span>${outside(r.url) ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">Open</a>` : ''}${r.step ? `<button class="sm" data-say="${esc(r.say)}">${r.step}</button>` : ''}</div>`).join('');
}

function drawLinks() { $('links').innerHTML = linkChips(); if ($('linkCard')) $('linkCard').innerHTML = linkCard(); }

async function loadLinks() {
  const path = P.path, next = await api('/api/links?path=' + encodeURIComponent(path));
  if (path === P.path) { LINKS = next; drawLinks(); }
}
setInterval(() => { if (P && !document.hidden) loadLinks().catch(() => {}); }, 60000);
