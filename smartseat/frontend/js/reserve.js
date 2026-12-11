/* Guest: reserve a table by picking it in the 3D room. */
(async () => {
  markNav();
  let META;
  try { META = await api('/meta'); } catch (e) { failed(e); return; }
  const T = META.tables, TB = id => T.find(t => t.id === id), fits = (s, p) => p <= s && s <= p + 2;
  const G = { party: 2, date: META.dates[0].date, slot: null, table: null, code: null, av: null, ts: null };
  try { G.code = localStorage.getItem('aurelia-code'); } catch (e) { /* storage off */ }
  $('g-phoneno').textContent = META.restaurant.phone;
  const floor = makeFloor('g', T, pick);

  async function load() {
    if (G.party > META.config.max_party_online) { G.av = null; G.ts = null; return render(); }
    try {
      G.av = await api(`/availability?party=${G.party}&date=${G.date}`);
      const s = G.av.slots.find(x => x.time === G.slot);
      if (!s || !s.open) { G.slot = null; G.table = null; }
      G.ts = G.slot == null ? null : (await api(`/availability/tables?party=${G.party}&date=${G.date}&time=${G.slot}`)).tables;
      if (G.table && !(G.ts || []).some(t => t.id === G.table && t.state === 'avail')) G.table = null;
    } catch (e) { failed(e); }
    render();
  }

  function render() {
    if (G.code) return renderDone();
    $('g-form').hidden = false; $('g-done').hidden = true;
    const big = G.party > META.config.max_party_online;
    $('g-party').textContent = big ? '7+ guests' : G.party + (G.party === 1 ? ' guest' : ' guests');
    $('g-big').hidden = !big; $('g-main').hidden = big;
    $('g-partynote').textContent = big || !G.av ? '' : `about ${G.av.dining_text} at the table`;
    if (big || !G.av) return;
    $('g-days').innerHTML = META.dates.map(d => `<button class="chip" data-d="${d.date}" aria-pressed="${d.date === G.date}"><b>${esc(d.wd)}</b>${esc(d.dm)}</button>`).join('');
    $('g-slots').innerHTML = G.av.slots.map(s => `<button class="slot" data-m="${s.time}" ${s.open ? '' : 'disabled'} aria-pressed="${s.time === G.slot}" aria-label="${fmt(s.time)}${s.open ? '' : ', unavailable'}">${sh(s.time)}</button>`).join('');
    $('g-slothint').textContent = G.av.open_count ? `${G.av.open_count} times open for ${G.party}. Struck-out times are full or already past.` : `Fully booked for ${G.party} on this date. Try another day.`;
    const inf = {};
    for (const t of T) {
      if (!G.ts) inf[t.id] = { st: fits(t.seats, G.party) ? 'idle' : 'unfit', sub: `${t.seats} seats`, aria: 'Pick a time first', dis: true };
      else { const s = G.ts.find(x => x.id === t.id); inf[t.id] = { st: s.state === 'avail' && t.id === G.table ? 'sel' : s.state, sub: t.id === G.table ? 'Your pick' : s.sub, aria: t.id === G.table ? 'Your pick' : s.aria, dis: s.dis }; }
    }
    floor.draw(inf);
    const sel = $('g-sel'), dl = META.dates.find(d => d.date === G.date);
    if (G.slot == null) { sel.className = 'selbox empty'; sel.textContent = 'Pick a time to see which tables are open.'; }
    else if (!G.table) { const n = G.ts.filter(t => t.state === 'avail').length; sel.className = 'selbox empty'; sel.textContent = `${n} table${n === 1 ? '' : 's'} open at ${fmt(G.slot)}. Tap one in the room.`; }
    else { const t = TB(G.table); sel.className = 'selbox'; sel.innerHTML = `<b>${t.n}</b> · ${esc(t.zone)} · ${t.seats} seats · ${esc(dl.long)}, ${fmt(G.slot)}`; }
    const b = $('g-submit'); b.disabled = !G.table;
    b.textContent = G.table ? `Reserve ${TB(G.table).n} · ${dl.wd} ${fmt(G.slot)}` : 'Choose a time and table';
  }

  async function renderDone() {
    let r;
    try { r = (await api('/reservations/' + encodeURIComponent(G.code))).reservation; }
    catch (e) { G.code = null; try { localStorage.removeItem('aurelia-code'); } catch (_) {} return load(); }
    $('g-form').hidden = true; const d = $('g-done'); d.hidden = false;
    const cx = r.status === 'cancelled';
    const st = { booked: 'Confirmed', seated: 'Seated, enjoy your evening', cancelled: 'Cancelled', no_show: 'Released, no arrival', done: 'Completed' }[r.status];
    d.innerHTML = `<div class="seal">${cx ? '×' : '✓'}</div><h3>${cx ? 'Reservation cancelled' : 'Your table is reserved'}</h3>
      <p class="muted">${cx ? 'The table has been released.' : `We look forward to welcoming you, ${esc(r.name.split(' ')[0])}.`}</p>
      <dl class="ticket"><div><dt>Booking code</dt><dd class="code">${esc(r.code)}</dd></div><div><dt>When</dt><dd>${esc(r.date_long)}, <span class="nw">${esc(r.time_label)}</span></dd></div>
      <div><dt>Table</dt><dd>${esc(r.table.label)} · ${esc(r.table.zone)}</dd></div><div><dt>Guests</dt><dd>${r.party}</dd></div>${r.occasion ? `<div><dt>Occasion</dt><dd>${esc(r.occasion)}</dd></div>` : ''}
      <div><dt>Status</dt><dd>${st}</dd></div></dl>
      ${r.status === 'booked' ? `<p class="hint">We hold your table for ${r.grace_min} minutes past ${esc(r.time_label)}.</p><button class="ghost warn" id="g-cancel">Cancel reservation</button>` : ''}
      <button class="ghost" id="g-again">Make another reservation</button>`;
    const c = $('g-cancel');
    if (c) c.onclick = async () => { c.disabled = true; try { await api(`/reservations/${encodeURIComponent(r.code)}/cancel`, { body: { by: 'guest' } }); renderDone(); } catch (e) { failed(e); c.disabled = false; } };
    $('g-again').onclick = () => { G.code = null; G.table = null; G.slot = null; try { localStorage.removeItem('aurelia-code'); } catch (_) {} ['g-name', 'g-phone', 'g-note'].forEach(i => $(i).value = ''); $('g-occ').value = ''; load(); };
  }

  function pick(id) {
    if (G.slot == null || G.code || !G.ts) return;
    const s = G.ts.find(x => x.id === id); if (!s || s.state !== 'avail') return;
    G.table = G.table === id ? null : id; render(); if (G.table) floor.focus(id);
  }

  $('g-minus').onclick = () => { G.party = Math.max(1, G.party - 1); G.table = null; load(); };
  $('g-plus').onclick = () => { G.party = Math.min(7, G.party + 1); G.table = null; load(); };
  $('g-days').onclick = e => { const c = e.target.closest('.chip'); if (c) { G.date = c.dataset.d; G.slot = null; G.table = null; load(); } };
  $('g-slots').onclick = e => { const c = e.target.closest('.slot'); if (c && !c.disabled) { G.slot = +c.dataset.m; G.table = null; load(); } };
  $('g-details').onsubmit = async e => {
    e.preventDefault(); const err = $('g-err'); err.textContent = ''; if (!G.table) return;
    const btn = $('g-submit'); btn.disabled = true;
    try {
      const { reservation } = await api('/reservations', { body: { name: $('g-name').value, phone: $('g-phone').value, party: G.party, date: G.date, time: G.slot, table_id: G.table, occasion: $('g-occ').value, note: $('g-note').value } });
      G.code = reservation.code; try { localStorage.setItem('aurelia-code', G.code); } catch (_) {}
      renderDone();
    } catch (ex) {
      err.textContent = ex.message; btn.disabled = false;
      if (ex.data && ex.data.field) { if (ex.data.field === 'table') { G.table = null; load(); } else { const f = $('g-' + ex.data.field); if (f) f.focus(); } }
    }
  };
  live(() => { if (G.code) renderDone(); else load(); });
  load();
})();
