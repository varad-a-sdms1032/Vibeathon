/* Shared helpers for every SmartSeat page: formatting, API calls, live updates, toasts, floor rendering. */
const $ = id => document.getElementById(id);
const fmt = m => { let h = Math.floor(m / 60) % 24; const mm = ((m % 60) + 60) % 60, ap = h >= 12 ? 'PM' : 'AM'; h = h % 12 || 12; return `${h}:${String(mm).padStart(2, '0')} ${ap}`; };
const sh = m => fmt(m).replace(/ (AM|PM)$/, '');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const CH = { web: 'Web', phone: 'Phone', whatsapp: 'WhatsApp', voice: 'Voice', walkin: 'Walk-in' };

async function api(path, opts = {}) {
  const init = { method: opts.method || (opts.body ? 'POST' : 'GET'), headers: { 'Content-Type': 'application/json' } };
  if (opts.body) init.body = JSON.stringify(opts.body);
  let r;
  try { r = await fetch('/api' + path, init); }
  catch (e) { const err = new Error("Can't reach the SmartSeat server. Is it running?"); err.status = 0; throw err; }
  let data = {};
  try { data = await r.json(); } catch (e) { /* empty body */ }
  if (!r.ok) { const err = new Error(data.error || `Request failed (${r.status})`); err.status = r.status; err.data = data; throw err; }
  return data;
}

let toastTimer;
function toast(title, text, isErr) {
  const el = $('toast'); if (!el) return;
  el.className = 'toast' + (isErr ? ' err' : '');
  el.innerHTML = `<b>${esc(title)}</b>${esc(text)}`;
  requestAnimationFrame(() => el.classList.add('on'));
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('on'), 4200);
}
const failed = e => toast('Something went wrong', e.message, true);

/* Live updates: the server pushes a small "something changed" message; pages refetch what they show. */
function live(onMsg) {
  const dot = $('conn');
  const es = new EventSource('/api/events/stream');
  es.onopen = () => { if (dot) { dot.classList.remove('off'); dot.lastChild.textContent = 'Live'; } };
  es.onerror = () => { if (dot) { dot.classList.add('off'); dot.lastChild.textContent = 'Reconnecting…'; } };
  let t;
  es.onmessage = e => { let m = {}; try { m = JSON.parse(e.data); } catch (_) { return; } if (m.kind === 'hello') return; clearTimeout(t); t = setTimeout(() => onMsg(m), 60); };
  return es;
}

function markNav() {
  const p = location.pathname.replace(/\/$/, '/index.html');
  document.querySelectorAll('.tabs a').forEach(a => { if (p.endsWith(a.getAttribute('href').replace('/', ''))) a.classList.add('cur'); });
}

/* ---------- 2D plan (fallback, and the "Plan" button) ---------- */
function chairsSvg(t) {
  const c = [];
  if (t.sh === 'r') { const r = (t.seats > 2 ? 32 : 24) + 14; for (let i = 0; i < t.seats; i++) { const a = -Math.PI / 2 + i * 2 * Math.PI / t.seats; c.push([t.x + r * Math.cos(a), t.y + r * Math.sin(a)]); } }
  else if (t.sh === 's') { const h = (t.seats > 2 ? 28 : 23) + 13; c.push([t.x, t.y - h], [t.x, t.y + h]); if (t.seats > 2) c.push([t.x - h, t.y], [t.x + h, t.y]); }
  else[-36, 0, 36].forEach(dx => c.push([t.x + dx, t.y - 38], [t.x + dx, t.y + 38]));
  return c.map(([x, y]) => `<circle class="ch" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="9"/>`).join('');
}
function shapeSvg(t, cls, g = 0) {
  if (t.sh === 'r') { const r = (t.seats > 2 ? 32 : 24) + g; return `<circle class="${cls}" cx="${t.x}" cy="${t.y}" r="${r}"/>`; }
  if (t.sh === 's') { const w = (t.seats > 2 ? 56 : 46) + g * 2; return `<rect class="${cls}" x="${t.x - w / 2}" y="${t.y - w / 2}" width="${w}" height="${w}" rx="${8 + g / 2}"/>`; }
  const w = 112 + g * 2, h = 50 + g * 2; return `<rect class="${cls}" x="${t.x - w / 2}" y="${t.y - h / 2}" width="${w}" height="${h}" rx="${10 + g / 2}"/>`;
}
function planSvg(pid, tables, infos) {
  let s = `<svg viewBox="0 0 1000 620" role="group" aria-label="Dining room floor plan"><defs><pattern id="hatch-${pid}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="var(--cream)"/><line x1="0" y1="0" x2="0" y2="8" stroke="var(--line)" stroke-width="3"/></pattern></defs>
  <rect class="room" x="20" y="20" width="960" height="580" rx="18"/><line class="win" x1="44" y1="22" x2="716" y2="22"/><line class="part" x1="740" y1="44" x2="740" y2="520"/>
  <text class="zl" x="44" y="52">Window</text><text class="zl" x="44" y="222">Main room</text><text class="zl" x="764" y="52">Terrace</text>
  <rect class="fx" x="60" y="532" width="360" height="40" rx="10"/><text class="fxt" x="240" y="557">Bar · walk-ins only</text>
  <rect class="fx" x="560" y="540" width="130" height="32" rx="8"/><text class="fxt" x="625" y="561">Reception</text><text class="fxt" x="625" y="596">Entrance ↓</text>`;
  for (const t of tables) {
    const i = infos[t.id] || { st: 'idle' };
    const sy = t.y + (t.sh === 'r' ? (t.seats > 2 ? 32 : 24) + 40 : t.sh === 's' ? (t.seats > 2 ? 28 : 23) + 40 : 65);
    s += `<g class="tb ${i.st}" data-id="${t.id}" tabindex="0" role="button" aria-label="${esc(`${t.n}, ${t.seats} seats, ${t.zone}. ${i.aria || ''}`)}">${chairsSvg(t)}${shapeSvg(t, 'ring', 7)}${shapeSvg(t, 'top').replace('class="top"', `class="top"${i.st === 'taken' ? ` style="fill:url(#hatch-${pid})"` : ''}`)}<text class="tl1" x="${t.x}" y="${t.y + 9}">${t.n}</text>${i.sub ? `<text class="tl2" x="${t.x}" y="${sy}">${esc(i.sub)}</text>` : ''}</g>`;
  }
  return s + '</svg>';
}

/* A floor = 3D room with a 2D fallback, plus the 3D / Top / Plan switch. */
function makeFloor(k, tables, onPick) {
  const f = { mode: '3d', infos: null, stage: $(k + '-stage'), plan: $(k + '-plan') };
  f.g = Floor3D(f.stage, tables, onPick);
  if (!f.g.ok) f.mode = 'plan';
  f.plan.onclick = e => { const g = e.target.closest('.tb'); if (g) onPick(+g.dataset.id); };
  f.plan.onkeydown = e => { const g = e.target.closest('.tb'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); onPick(+g.dataset.id); } };
  const sync = () => {
    f.stage.hidden = f.mode === 'plan'; f.plan.hidden = f.mode !== 'plan';
    document.querySelectorAll(`.vt[data-for="${k}"] button`).forEach(b => { b.setAttribute('aria-pressed', b.dataset.m === f.mode); if (!f.g.ok && b.dataset.m !== 'plan') b.hidden = true; });
    if (f.infos) f.draw(f.infos);
  };
  f.draw = infos => { f.infos = infos; if (f.mode === 'plan') f.plan.innerHTML = planSvg(k, tables, infos); else f.g.set(infos); };
  f.focus = id => { if (f.mode !== 'plan') f.g.focus(id); };
  const vt = document.querySelector(`.vt[data-for="${k}"]`);
  if (vt) vt.onclick = e => { const b = e.target.closest('button'); if (!b) return; f.mode = b.dataset.m; if (f.mode !== 'plan' && f.g.ok) requestAnimationFrame(() => f.g.view(f.mode)); sync(); };
  sync();
  return f;
}
