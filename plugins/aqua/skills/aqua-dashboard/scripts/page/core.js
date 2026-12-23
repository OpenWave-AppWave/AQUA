// Shared by every part of the page: the server's API, Markdown, diagrams.
const signed = () => ({'X-Aqua-Key': localStorage.aquaKey || ''});  // beside the cookie
const FOLDER = '<svg class="i" viewBox="0 0 24 24"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>';
const theme = t => {
  document.documentElement.dataset.theme = t; localStorage.aquaTheme = t;
  document.querySelectorAll('.mmd[data-done]').forEach(el => delete el.dataset.done);  // drawn again in the new colours
};
theme(localStorage.aquaTheme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let P = null, current = null, source = null;

async function api(path, body) {
  const r = await fetch(path, body ? {method: 'POST', headers: {'Content-Type': 'application/json', ...signed()}, body: JSON.stringify(body)}
    : {headers: signed()});
  const data = await r.json();
  // The page is read from the disk, so after an update it can be newer than the server that still runs.
  if (r.status === 404 && data.error === 'not found') throw new Error('AQUA was updated while the dashboard was running. Stop it (Ctrl+C) and start it again: aqua .');
  if (!r.ok) throw new Error(data.error || r.status);
  return data;
}

// Markdown: enough for Spec Kit files. Everything is escaped first.
function inline(s) {
  return esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|\W)\*([^*]+)\*(?=\W|$)/g, '$1<i>$2</i>').replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}
function md(src) {
  const out = [], lines = String(src || '').replace(/^---\n[\s\S]*?\n---\n/, '').split('\n');
  let list = null, para = [];
  const flush = () => { if (para.length) out.push('<p>' + inline(para.join(' ')) + '</p>'); para = []; if (list) { out.push('</' + list + '>'); list = null; } };
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (l.startsWith('```')) { flush(); const code = [], lang = l.slice(3).trim(); while (++i < lines.length && !lines[i].startsWith('```')) code.push(lines[i]); out.push(lang === 'mermaid' ? `<div class="mmd" data-src="${esc(code.join('\n'))}"></div>` : '<pre><code>' + esc(code.join('\n')) + '</code></pre>'); continue; }
    let m;
    if ((m = l.match(/^(#{1,6})\s+(.*)/))) { flush(); const n = Math.min(m[1].length, 3); out.push(`<h${n}>${inline(m[2])}</h${n}>`); continue; }
    if (/^\s*\|.*\|\s*$/.test(l)) {
      flush(); const rows = [];
      for (; i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i]); i++) if (!/^\s*\|[\s:|-]+\|\s*$/.test(lines[i])) rows.push(lines[i].trim().slice(1, -1).split('|'));
      i--; out.push('<table>' + rows.map((r, k) => '<tr>' + r.map(c => k ? `<td>${inline(c.trim())}</td>` : `<th>${inline(c.trim())}</th>`).join('') + '</tr>').join('') + '</table>'); continue;
    }
    if ((m = l.match(/^\s*([-*]|\d+\.)\s+(.*)/))) {
      const kind = /\d/.test(m[1]) ? 'ol' : 'ul';
      if (para.length || list !== kind) { flush(); out.push('<' + kind + '>'); list = kind; }
      const t = m[2].match(/^\[([ xX])\]\s*(.*)/);
      out.push(t ? `<li class="${t[1] === ' ' ? '' : 'done'}">${t[1] === ' ' ? '☐' : '☑'} ${inline(t[2])}</li>` : `<li>${inline(m[2])}</li>`); continue;
    }
    if (!l.trim()) { flush(); continue; }
    if (list) flush();
    para.push(l.trim());
  }
  flush();
  return '<div class="md">' + out.join('') + '</div>';
}

// Diagrams: whatever puts a .mmd on the page, this draws it. A broken one shows
// its error and its text, and the others still appear.
const drawings = new Map();
async function drawDiagrams() {
  if (!window.mermaid) {
    if (document.readyState === 'complete') document.querySelectorAll('.mmd:not([data-done])').forEach(el => { el.dataset.done = '1'; el.innerHTML = `<p class="muted">Diagrams are drawn by the Mermaid library, which this computer does not have yet.</p><p><button class="sm" data-mermaid>Download Mermaid (from cdn.jsdelivr.net)</button></p><pre><code>${esc(el.dataset.src)}</code></pre>`; });
    return;
  }
  const dark = document.documentElement.dataset.theme === 'dark';
  for (const el of document.querySelectorAll('.mmd:not([data-done])')) {
    el.dataset.done = '1';
    const src = el.dataset.src, key = dark + src;
    try {
      if (!drawings.has(key)) {
        mermaid.initialize({startOnLoad: false, securityLevel: 'strict', suppressErrorRendering: true, theme: dark ? 'dark' : 'neutral'});
        drawings.set(key, (await mermaid.render('mmd' + drawings.size + Date.now(), src)).svg);
      }
      el.innerHTML = drawings.get(key);
      markSteps(el);
    } catch (e) { el.innerHTML = `<p class="err">This diagram cannot be drawn: ${esc(String(e && e.message || e).split('\n')[0])}</p><pre><code>${esc(src)}</code></pre>`; }
  }
}
// The user asks for the library: the server downloads it, then the page loads it.
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-mermaid]');
  if (!b) return;
  b.disabled = true; b.textContent = 'Downloading…';
  const failed = () => { b.disabled = false; b.textContent = 'Could not download. Try again'; };
  try {
    await api('/api/mermaid', {});
    const tag = document.createElement('script');
    Object.assign(tag, {integrity: document.querySelector('script[src="/mermaid.js"]').integrity, crossOrigin: 'anonymous', src: '/mermaid.js', onerror: failed,
      onload: () => document.querySelectorAll('.mmd[data-done]').forEach(el => delete el.dataset.done)});
    document.head.append(tag);
  } catch { failed(); }
});
new MutationObserver(drawDiagrams).observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ['data-done']});
addEventListener('load', drawDiagrams);

function frontmatter(text) {
  const m = String(text || '').match(/^---\n([\s\S]*?)\n---/), meta = {};
  if (m) for (const l of m[1].split('\n')) { const k = l.match(/^(\w[\w-]*):\s*(.*)$/); if (k) meta[k[1]] = k[2].replace(/^["']|["']$/g, ''); }
  return meta;
}

const tone = s => /^(done|final|pass|passed|ran)/.test(s) ? 'ok' : /^(pending|proposed|set up)/.test(s) ? 'warn' : /fail|error/.test(s) ? 'bad' : '';
const badge = s => `<span class="badge ${tone(String(s))}">${esc(s)}</span>`;

