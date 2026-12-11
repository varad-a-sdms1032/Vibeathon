/* Guest: live walk-in wait, best time to leave, join the queue from home. */
(() => {
  markNav();
  const W = { party: 2, travel: 20, arrive: null, myId: null, data: null };
  try { W.myId = +localStorage.getItem('aurelia-queue') || null; } catch (e) { /* storage off */ }
  const TRAVEL = [10, 20, 30, 45, 60];

  async function load() {
    try { W.data = await api(`/wait?party=${W.party}&travel=${W.travel}${W.arrive != null ? '&arrive=' + W.arrive : ''}`); }
    catch (e) { failed(e); return; }
    if (W.data.plan && W.data.plan.mode !== 'plan') W.arrive = null;
    render(); renderMine();
  }

  function render() {
    const d = W.data, p = W.party;
    $('w-party').textContent = p + (p === 1 ? ' guest' : ' guests');
    $('w-live').textContent = `Live · ${d.clock.label}`;
    $('w-now').textContent = d.closed ? 'Kitchen closed' : d.now.label;
    $('w-ahead').textContent = `${d.ahead} part${d.ahead === 1 ? 'y' : 'ies'} already in the queue · last seating ${d.last_seating_label}`;
    $('w-travel').innerHTML = TRAVEL.map(m => `<button class="chip" data-m="${m}" aria-pressed="${m === W.travel}"><b>${m} min</b>${m <= 10 ? 'nearby' : m <= 30 ? 'across town' : 'farther'}</button>`).join('');
    const pl = d.plan;
    if (!pl) $('w-best').innerHTML = `<p class="k">Tonight</p><p class="big">No walk-in tables left</p><p>Every table is taken until last seating. You can reserve for another evening.</p>`;
    else {
      const ln = d.leave_now;
      $('w-best').innerHTML = `<p class="k">${pl.mode === 'plan' ? 'Your plan' : 'Best time to leave'}</p><p class="big">${pl.leave_now ? 'Leave now' : 'Leave at ' + esc(pl.leave_label)}</p>
        <div class="row"><span>Arrive about <b class="nw">${esc(pl.arrive_label)}</b></span><span>Expected wait <b class="nw">${esc(pl.wait_label)}</b></span></div>
        ${!pl.leave_now && ln.wait != null ? `<p class="vs">Leaving now instead: arrive ${esc(ln.arrive_label)} and wait about ${esc(ln.label)}${d.saved_min > 0 ? `, so waiting until ${esc(pl.leave_label)} saves about ${d.saved_min} min at the door` : ''}.</p>` : ''}`;
    }
    const mx = Math.max(30, ...d.forecast.map(f => f.wait || 0));
    $('w-fc').innerHTML = d.forecast.map(f => {
      const ok = f.reach && f.wait != null, cls = !ok ? 'out' : f.wait < 15 ? '' : f.wait < 35 ? 'mid' : 'hi', ht = f.wait == null ? 100 : Math.max(4, f.wait / mx * 100);
      return `<button class="c ${cls}${pl && f.a === pl.arrive ? ' pick' : ''}" role="listitem" data-a="${f.a}" ${ok ? '' : 'disabled'} aria-label="Arrive ${sh(f.a)}: ${f.reach ? esc(f.wait_label) : 'too soon to get here'}"><span class="v">${ok ? (f.wait === 0 ? '0' : f.wait + 'm') : ''}</span><span class="bar" style="height:${ht.toFixed(0)}%"></span><span class="t">${esc(f.label)}</span></button>`;
    }).join('');
  }

  async function renderMine() {
    const box = $('w-join'), d = W.data;
    if (W.myId) {
      let e;
      try { e = (await api('/queue/' + W.myId)).entry; } catch (_) { W.myId = null; try { localStorage.removeItem('aurelia-queue'); } catch (x) {} return renderMine(); }
      if (e.status === 'waiting') {
        box.innerHTML = `<div class="qcard"><h3>You're in the queue, ${esc(e.name.split(' ')[0])}</h3><p class="muted" style="margin:0">We'll message you when your table is about 10 minutes away.</p>
          <div class="qpos"><div><b>#${e.pos ?? '–'}</b>in line</div><div><b>${e.eta > d.clock.now ? sh(e.eta) : 'Here'}</b>${e.eta > d.clock.now ? 'you arrive' : 'arrived'}</div><div><b>${e.ready_at != null ? sh(e.ready_at) : '–'}</b>table ready</div></div>
          <button class="ghost warn" id="w-leave">Leave the queue</button></div>`;
        $('w-leave').onclick = async () => { try { await api(`/queue/${e.id}/leave`, { body: { by: 'guest' } }); W.myId = null; try { localStorage.removeItem('aurelia-queue'); } catch (_) {} load(); } catch (x) { failed(x); } };
        return;
      }
      box.innerHTML = `<div class="qcard"><h3>${e.status === 'seated' ? 'Your table is ready' : 'You left the queue'}</h3><p class="muted" style="margin:0">${e.status === 'seated' ? 'You have been seated. Enjoy your evening.' : 'Join again any time.'}</p><button class="ghost" id="w-new">Done</button></div>`;
      $('w-new').onclick = () => { W.myId = null; try { localStorage.removeItem('aurelia-queue'); } catch (_) {} renderMine(); };
      return;
    }
    if (!d.plan || d.closed) { box.innerHTML = ''; return; }
    box.innerHTML = `<form class="f qcard" id="w-form" novalidate><h3>Hold my place in line</h3><p class="muted" style="margin:0 0 4px">Join from home and arrive around ${esc(d.plan.arrive_label)}. The host sees you coming.</p>
      <div class="two"><label>Name<input id="w-name" autocomplete="name" placeholder="Aditya Rane"></label><label>Phone<input id="w-phone" type="tel" placeholder="98220 12345"></label></div>
      <button class="cta" type="submit">Join the queue · arrive ${esc(d.plan.arrive_label)}</button><p class="err" id="w-err" role="alert"></p></form>`;
    $('w-form').onsubmit = async ev => {
      ev.preventDefault();
      try {
        const { entry } = await api('/queue', { body: { name: $('w-name').value, phone: $('w-phone').value, party: W.party, eta: W.data.plan.arrive } });
        W.myId = entry.id; try { localStorage.setItem('aurelia-queue', entry.id); } catch (_) {}
        load();
      } catch (x) { $('w-err').textContent = x.message; }
    };
  }

  $('w-minus').onclick = () => { W.party = Math.max(1, W.party - 1); W.arrive = null; load(); };
  $('w-plus').onclick = () => { W.party = Math.min(6, W.party + 1); W.arrive = null; load(); };
  $('w-travel').onclick = e => { const c = e.target.closest('.chip'); if (c) { W.travel = +c.dataset.m; W.arrive = null; load(); } };
  $('w-fc').onclick = e => { const c = e.target.closest('.c'); if (c && !c.disabled) { W.arrive = +c.dataset.a; load(); } };
  live(load);
  load();
})();
