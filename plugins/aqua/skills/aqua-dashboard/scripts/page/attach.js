// Files for Claude: dropped on the page, pasted, or picked. The server keeps a copy
// outside the project, and the message names it, so Claude reads it like any file.
const kept = {prompt: [], mapPrompt: []}, MAX = 50 * 1024 * 1024;  // one list for each message box
let attachTo = 'prompt';
const size = n => n < 1024 ? n + ' B' : n < 1048576 ? Math.round(n / 1024) + ' KB' : (n / 1048576).toFixed(1) + ' MB';
const CLIP = '<svg class="i" viewBox="0 0 24 24"><path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>';

function drawFiles(to) {
  $(to + 'Files').innerHTML = kept[to].map((f, i) => `<span class="file-chip ${f.error ? 'failed' : f.path ? '' : 'busy'}" title="${esc(f.error || f.name)}">
    ${f.url ? `<img src="${f.url}" alt="">` : CLIP}<span class="name">${esc(f.name)}</span><small>${esc(f.error || (f.path ? size(f.size) : 'Adding…'))}</small><button data-unfile="${i}" data-from="${to}" aria-label="Remove ${esc(f.name)}">×</button></span>`).join('');
}

async function upload(f, file) {
  try {
    if (file.size > MAX) throw new Error('Larger than 50 MB');
    const r = await fetch('/api/attach?t=' + encodeURIComponent(T) + '&path=' + encodeURIComponent(P.path) + '&name=' + encodeURIComponent(file.name), {method: 'POST', body: file});
    const said = await r.json();
    if (!r.ok) throw new Error(said.error);
    f.path = said.path;
  } catch (e) { f.error = e instanceof TypeError ? 'Could not be read' : e.message; }
}

function attach(files, to) {
  if (!P) return;
  for (const file of files) {
    const f = {name: file.name || 'file', size: file.size, url: /^image\/(png|jpeg|gif|webp)$/.test(file.type) ? URL.createObjectURL(file) : ''};
    kept[to].push(f);
    f.job = upload(f, file).then(() => drawFiles(to));
  }
  drawFiles(to);
  $(to).focus();
}

// The paths to send, once all are copied. A file that failed stops the message, so
// nobody thinks Claude has seen it.
async function filesOf(to) {
  await Promise.all(kept[to].map(f => f.job));
  if (kept[to].some(f => f.error)) throw new Error('One of the files could not be added. Remove it or try again.');
  return kept[to].map(f => f.path);
}
function dropFiles(to) { kept[to].forEach(f => f.url && URL.revokeObjectURL(f.url)); kept[to] = []; drawFiles(to); }

// A message as it is shown: its text, and the files as chips.
function said(text) {
  const [, words, list] = String(text).match(/^([\s\S]*?)\n*Attached files, read them first:\n((?:- .+(?:\n|$))+)\s*$/) || [null, text, ''];
  const files = list.split('\n').filter(Boolean).map(l => l.slice(2));
  return esc(words) + (files.length ? `<span class="files">${files.map(p => `<span class="file-chip" title="${esc(p)}">${CLIP}<span class="name">${esc(p.split(/[\\/]/).pop())}</span></span>`).join('')}</span>` : '');
}

// Anywhere on the page counts. A miss must not make the browser open the file instead.
const target = () => $('map').hidden ? 'prompt' : 'mapPrompt';
const hasFiles = e => e.dataTransfer && [...e.dataTransfer.types].includes('Files');
let leaving = 0;
addEventListener('dragover', e => {
  if (!hasFiles(e)) return;
  e.preventDefault();
  const no = !P || document.querySelector('dialog[open]');
  e.dataTransfer.dropEffect = no ? 'none' : 'copy';
  document.body.classList.toggle('dropping', !no);
  clearTimeout(leaving); leaving = setTimeout(() => document.body.classList.remove('dropping'), 250);  // dragover repeats while the file is over the page
});
addEventListener('drop', e => {
  if (!hasFiles(e)) return;
  e.preventDefault();
  document.body.classList.remove('dropping');
  if (document.querySelector('dialog[open]')) return;
  const items = [...e.dataTransfer.items].filter(i => i.kind === 'file'), folder = i => { const x = i.webkitGetAsEntry && i.webkitGetAsEntry(); return x && x.isDirectory; };
  const files = items.filter(i => !folder(i)).map(i => i.getAsFile()).filter(Boolean), to = target();
  if (to === 'prompt') tab('claude');
  if (items.some(folder)) alert('A folder cannot be attached. Drop the files in it, or give Claude its path.');
  if (files.length) attach(files, to);
});
for (const to of Object.keys(kept)) $(to).addEventListener('paste', e => {
  const files = [...e.clipboardData.files];
  if (!files.length || e.clipboardData.getData('text/plain')) return;  // text copied from Office comes with a picture of itself
  e.preventDefault();
  attach(files, to);
});
$('filePick').onchange = () => { attach($('filePick').files, attachTo); $('filePick').value = ''; };
document.addEventListener('click', e => {
  const b = e.target.closest('[data-attach], [data-unfile]'); if (!b) return;
  if (b.dataset.attach) { attachTo = b.dataset.attach; return $('filePick').click(); }
  const [f] = kept[b.dataset.from].splice(b.dataset.unfile, 1);
  if (f.url) URL.revokeObjectURL(f.url);
  drawFiles(b.dataset.from);
});
