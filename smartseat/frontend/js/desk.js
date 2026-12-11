/* Staff: reception desk. Everything comes from GET /api/host/snapshot and refreshes on every live update. */
(async () => {
  markNav();
  let META;
  try { META = await api('/meta'); } catch (e) { failed(e); return; }
  const T = META.tables, TB = id => T.find(t => t.id === id);
  let snap = null, flash = false;
  const floor = makeFloor('d', T, id => {
    const t = TB(id), i = snap && snap.tables.find(x => x.id === id);
    $('d-detail').textContent = `${t.n} · ${t.seats} seats · ${t.zone}. ${i ? i.aria : ''}`;
  });

  async function load() {
    try { snap = await api('/host/snapshot'); } catch (e) { failed(e); return; }
    render();
  }

  function render() {
    const s = snap;
    $('d-clock').textContent = 'Fri 11 Dec · ' + s.clock.label;
    $('d-kpis').innerHTML = s.kpis.map(k => `<div class="card kpi${flash ? ' flash' : ''}"><p>${esc(k.label)}</p><b>${esc(k.value)}</b><small>${esc(k.sub)}</small></div>`).join('');
    flash = false;
    const inf = {}; s.tables.forEach(t => inf[t.id] = { st: t.state, sub: t.sub, aria: t.aria, party: t.party, isnew: t.isnew });
    floor.draw(inf);
    const ai = s.ai;
    $('d-ai').innerHTML = `<span class="tag">${ai.idle ? 'AI host' : 'AI host · what changed'}</span><p class="head">${esc(ai.head)}</p><ul>${(ai.ops || []).map(l => `<li class="op">${esc(l)}</li>`).join('')}${ai.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>`;
    $('d-queue').innerHTML = s.queue.length ? s.queue.map(q => `<div class="bk"><span class="tm">#${q.pos}</span><span class="nm">${esc(q.name)} · ${q.party}</span>
      <span class="acts"><button class="seat" data-qseat="${q.id}" ${q.ready_now ? '' : 'disabled'}>Seat${q.ready_now ? ' at ' + esc(q.table) : ''}</button><button data-qrm="${q.id}">Remove</button></span>
      <span class="meta">${q.remote ? `<span class="badge rem">Remote</span><span>${q.eta > s.clock.now ? 'arriving ' + esc(q.eta_label) : 'arrived'}</span>` : `<span class="badge">At the door</span><span>waiting ${q.waiting_min} min</span>`}<span>table ready ${q.ready_at != null ? (q.ready_now ? 'now' : esc(q.ready_label)) : 'not tonight'}</span></span></div>`).join('') : '<p class="empty">No one is waiting.</p>';
    $('d-up').innerHTML = s.upcoming.length ? s.upcoming.map(b => `<div class="bk${b.isnew ? ' new' : ''}"><span class="tm">${b.today ? '' : esc(b.day) + ' '}${esc(b.time_label)}</span><span class="nm">${esc(b.name)} · ${b.party}</span>
      <span class="acts">${b.today ? `<button class="seat" data-seat="${esc(b.code)}">Seat</button>` : ''}<button data-cancel="${esc(b.code)}">Cancel</button></span>
      <span class="meta"><span>${esc(b.table)}</span><span class="badge ${b.channel === 'web' ? 'web' : ''}">${CH[b.channel] || esc(b.channel)}</span><span class="badge ${b.risk >= 50 ? 'hi' : ''}">Risk ${b.risk}</span>${b.isnew ? '<span class="badge web">New</span>' : ''}${b.occasion ? `<span>${esc(b.occasion)}</span>` : ''}${b.note ? `<span>“${esc(b.note)}”</span>` : ''}</span></div>`).join('') : '<p class="empty">No upcoming reservations.</p>';
    const tl = s.timeline, pc = m => Math.max(0, Math.min(100, (m - tl.start) / tl.width * 100));
    const ticks = []; for (let m = tl.start; m <= tl.start + tl.width; m += 60) ticks.push(`<span style="left:${pc(m)}%">${fmt(m).replace(':00', '')}</span>`);
    $('d-tl').innerHTML = `<div class="tlh"><span></span><div class="ax">${ticks.join('')}</div></div>` + tl.rows.map(r => `<div class="tlr"><span class="tn">${esc(r.label)} <small>${r.seats} · ${esc(r.zone.split(' ')[0])}</small></span><div class="lane">${r.bars.map(b => { const l = pc(b.start); return `<div class="b ${b.status}${b.isnew ? ' isnew' : ''}" style="left:${l}%;width:${pc(b.start + b.dur) - l}%" title="${esc(b.title)}">${esc(b.name)} · ${b.party}</div>`; }).join('')}<div class="nowl" style="left:${pc(tl.now)}%"></div></div></div>`).join('');
    $('d-feed').innerHTML = s.feed.map(f => `<div><time>${esc(f.label)}</time><span>${esc(f.text)}</span></div>`).join('');
  }

  const act = async (fn) => { try { await fn(); } catch (e) { failed(e); } };
  $('d-up').onclick = e => {
    const s = e.target.closest('[data-seat]'), c = e.target.closest('[data-cancel]');
    if (s) act(() => api(`/reservations/${encodeURIComponent(s.dataset.seat)}/seat`, { method: 'POST' }));
    if (c) act(() => api(`/reservations/${encodeURIComponent(c.dataset.cancel)}/cancel`, { body: { by: 'desk' } }));
  };
  $('d-queue').onclick = e => {
    const s = e.target.closest('[data-qseat]'), r = e.target.closest('[data-qrm]');
    if (s) act(() => api(`/queue/${s.dataset.qseat}/seat`, { method: 'POST' }));
    if (r) act(() => api(`/queue/${r.dataset.qrm}/leave`, { body: { by: 'desk' } }));
  };
  $('d-step').onclick = () => act(() => api('/clock/step', { body: { minutes: 15 } }));
  $('d-reset').onclick = () => act(() => api('/demo/reset', { method: 'POST' }));

  live(async m => {
    if (m.toast) toast(m.toast.title, m.toast.text);
    if (m.kind === 'reservation.created' || m.kind === 'queue.joined' || m.kind === 'reservation.cancelled') flash = true;
    await load();
    if (m.kind === 'reservation.created' && m.date === snap.clock.date) { floor.focus(m.table_id); setTimeout(() => { if (floor.mode !== 'plan') floor.g.view('3d'); }, 3500); }
  });
  load();
})();
