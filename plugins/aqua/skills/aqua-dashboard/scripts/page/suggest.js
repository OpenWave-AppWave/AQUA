// Suggestions in the chat box: / for skills and commands, @ for files.
const box = $('prompt'), pop = $('suggest');
let options = [], picked = 0, from = 0, lists = {};

// Asked once per project and session, again when the list is opened anew.
async function listOf(kind) {
  const key = kind + P.path;
  if (!lists[key]) lists[key] = api(`/api/${kind}?path=` + encodeURIComponent(P.path)).catch(() => { delete lists[key]; return []; });
  return lists[key];
}

function rank(name, q) {
  const n = name.toLowerCase(), last = n.split(/[:/]/).pop();
  return n === q ? 0 : n.startsWith(q) ? 1 : last.startsWith(q) ? 2 : n.includes(q) ? 3 : -1;
}

async function suggest() {
  const before = box.value.slice(0, box.selectionStart);
  const slash = before.match(/^\/([^\n]*)$/), at = before.match(/(?:^|\s)@([^\s]*)$/);
  if (!P || box.selectionStart !== box.selectionEnd || !(slash || at)) return hush();
  const q = (at || slash)[1].toLowerCase();
  const all = at ? (await listOf('files')).map(f => ({name: f})) : await listOf('commands');
  if (box.value.slice(0, box.selectionStart) !== before) return;  // the user typed on meanwhile
  from = before.length - q.length;
  options = all.map((o, i) => ({...o, i, r: rank(o.name, q)}))
    .map(o => o.r < 0 && !at && q.length > 2 && (o.description || '').toLowerCase().includes(q) ? {...o, r: 4} : o)
    .filter(o => o.r >= 0).sort((a, b) => a.r - b.r || (at ? a.name.length - b.name.length : 0) || a.i - b.i).slice(0, 60);
  picked = 0;
  if (!options.length) return hush();
  pop.innerHTML = options.map((o, i) => `<div role="option" id="opt${i}" data-pick-option="${i}"><b>${at ? '' : '/'}${esc(o.name)}</b>${o.hint ? ` <span class="muted mono">${esc(o.hint)}</span>` : ''}${o.from ? `<span class="badge">${esc(o.from)}</span>` : ''}${o.description ? `<div class="muted">${esc(o.description)}</div>` : ''}</div>`).join('');
  pop.hidden = false; pop.scrollTop = 0; pop.dataset.kind = at ? 'files' : 'commands';
  mark();
}

function hush() { pop.hidden = true; options = []; box.removeAttribute('aria-activedescendant'); box.setAttribute('aria-expanded', 'false'); }

function mark() {
  [...pop.children].forEach((x, i) => x.setAttribute('aria-selected', i === picked));
  pop.children[picked].scrollIntoView({block: 'nearest'});
  box.setAttribute('aria-activedescendant', 'opt' + picked); box.setAttribute('aria-expanded', 'true');
}

function take(i) {
  const text = options[i].name + ' ', end = box.selectionStart;
  box.value = box.value.slice(0, from) + text + box.value.slice(end);
  box.selectionStart = box.selectionEnd = from + text.length;
  hush(); box.focus();
}

// The keys the open list takes for itself. Says whether it did.
function suggestKey(e) {
  if (pop.hidden || e.isComposing) return false;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { picked = (picked + (e.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length; mark(); }
  else if (e.key === 'Escape') hush();
  else if (e.key === 'Tab' && !e.shiftKey) take(picked);
  else if (e.key === 'Enter' && !e.shiftKey) {
    // A command typed in full is sent, not completed.
    if (pop.dataset.kind === 'commands' && options[picked].name.toLowerCase() === box.value.slice(1).trim().toLowerCase()) { hush(); return false; }
    take(picked);
  } else return false;
  e.preventDefault();
  return true;
}

box.addEventListener('input', suggest);
box.addEventListener('focus', () => { if (pop.hidden) lists = {}; });  // a skill added since then shows up
box.addEventListener('blur', () => setTimeout(hush, 150));  // after a click on the list
pop.addEventListener('mousedown', e => { const o = e.target.closest('[data-pick-option]'); if (o) { e.preventDefault(); take(+o.dataset.pickOption); } });
