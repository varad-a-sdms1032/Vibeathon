"""SmartSeat engine: pure functions, no database.

Everything works on plain dicts so it can be unit-tested without Flask or SQLite.
Times are minutes from midnight of the service date (20:10 -> 1210).
"""
from math import ceil

DEFAULTS = {
    "buffer": 10,            # minutes to reset a table between parties
    "hold": 45,              # a booked table is held this long before the booking
    "grace": 15,             # minutes we wait for a late booking before releasing it
    "first_slot": 19 * 60,   # first bookable time
    "last_slot": 22 * 60,    # last bookable time
    "last_seating": 22 * 60 + 15,  # last walk-in seating
    "slot_step": 15,
    "book_lead": 20,         # online bookings for tonight must be at least this far ahead
    "dining": {"2": 90, "4": 105, "6": 120},  # minutes at the table by party size
    "max_party_online": 6,
}

ACTIVE = ("booked", "seated")


def fmt(m):
    h, mm = (m // 60) % 24, m % 60
    ap = "PM" if h >= 12 else "AM"
    h = h % 12 or 12
    return f"{h}:{mm:02d} {ap}"


def short(m):
    return fmt(m).rsplit(" ", 1)[0]


def dur_for(party, cfg):
    d = cfg["dining"]
    return d["2"] if party <= 2 else d["4"] if party <= 4 else d["6"]


def dur_text(minutes):
    h, m = divmod(minutes, 60)
    return f"{h} h {m:02d}" if m else f"{h} h"


def fits(seats, party):
    """A table suits a party if it has enough seats and wastes at most 2."""
    return party <= seats <= party + 2


def overlaps(s1, d1, s2, d2, buf):
    return s1 < s2 + d2 + buf and s2 < s1 + d1 + buf


def table_busy(resv, table_id, date, start, dur, cfg, exclude=None):
    return any(
        r["table_id"] == table_id and r["date"] == date and r["status"] in ACTIVE
        and r["id"] != exclude and overlaps(start, dur, r["start"], r["dur"], cfg["buffer"])
        for r in resv
    )


def slots(cfg):
    return list(range(cfg["first_slot"], cfg["last_slot"] + 1, cfg["slot_step"]))


def slot_past(date, today, now, t, cfg):
    return date < today or (date == today and t < now + cfg["book_lead"])


def table_open(t, party, date, start, resv, cfg):
    return fits(t["seats"], party) and not table_busy(resv, t["id"], date, start, dur_for(party, cfg), cfg)


def slot_states(tables, resv, party, date, today, now, cfg):
    out = []
    for s in slots(cfg):
        if slot_past(date, today, now, s, cfg):
            out.append({"time": s, "open": False, "reason": "past"})
        elif any(table_open(t, party, date, s, resv, cfg) for t in tables):
            out.append({"time": s, "open": True, "reason": None})
        else:
            out.append({"time": s, "open": False, "reason": "full"})
    return out


def table_states(tables, resv, party, date, start, cfg):
    out = []
    for t in tables:
        if not fits(t["seats"], party):
            small = t["seats"] < party
            out.append({"id": t["id"], "state": "unfit", "dis": True, "sub": f"{t['seats']} seats",
                        "aria": "Too small for your party" if small else "Too large for your party"})
        elif table_busy(resv, t["id"], date, start, dur_for(party, cfg), cfg):
            out.append({"id": t["id"], "state": "taken", "dis": True, "sub": "Reserved", "aria": "Reserved"})
        else:
            out.append({"id": t["id"], "state": "avail", "dis": False, "sub": f"{t['seats']} seats", "aria": "Open"})
    return out


# ---------------- walk-ins: queue placement, waits, forecast ----------------

def _sorted(tables):
    return sorted(tables, key=lambda t: (t["seats"], t["id"]))


def earliest(V, tables_sorted, party, frm, cfg):
    """Earliest time >= frm when a suitable table is free for the whole meal. V = [(table_id, start, dur)]."""
    d = dur_for(party, cfg)
    s = frm
    while s <= cfg["last_seating"]:
        for t in tables_sorted:
            if fits(t["seats"], party) and not any(
                v[0] == t["id"] and overlaps(s, d, v[1], v[2], cfg["buffer"]) for v in V
            ):
                return {"t": s, "table": t["id"]}
        s += 5
    return None


def place_queue(tables, resv_today, queue, now, cfg):
    """Seat queued parties in joining order on paper. Returns the busy list V and each party's place."""
    V = [(r["table_id"], r["start"], r["dur"]) for r in resv_today if r["status"] in ACTIVE]
    ts = _sorted(tables)
    res = {}
    waiting = sorted([q for q in queue if q["status"] == "waiting"], key=lambda q: (q["joined"], q["id"]))
    for i, q in enumerate(waiting, 1):
        r = earliest(V, ts, q["party"], max(now, q["eta"]), cfg)
        res[q["id"]] = {"pos": i, "t": r["t"] if r else None, "table": r["table"] if r else None}
        if r:
            V.append((r["table"], r["t"], dur_for(q["party"], cfg)))
    return V, res


def wait_at(tables, V, party, arrive, cfg):
    r = earliest(V, _sorted(tables), party, arrive, cfg)
    return r["t"] - arrive if r else None


def wait_label(w):
    if w is None:
        return "No table tonight"
    return "Seat now" if w == 0 else f"{w}–{w + 10} min"


def forecast(tables, V, party, travel, now, cfg):
    out = []
    a = int(ceil(now / 15) * 15)
    while a <= cfg["last_slot"]:
        w = wait_at(tables, V, party, a, cfg)
        out.append({"a": a, "label": short(a), "wait": w, "wait_label": wait_label(w), "reach": a >= now + travel})
        a += 15
    return out


def plan_visit(fc, travel, now, arrive=None):
    reach = [f for f in fc if f["reach"] and f["wait"] is not None]
    if not reach:
        return None
    best = min(reach, key=lambda f: (f["wait"], f["a"]))
    mode = "best"
    if arrive is not None:
        pick = next((f for f in reach if f["a"] == arrive), None)
        if pick:
            best, mode = pick, "plan"
    leave = best["a"] - travel
    return {"arrive": best["a"], "arrive_label": fmt(best["a"]), "leave": leave, "leave_label": fmt(leave),
            "leave_now": leave <= now + 2, "wait": best["wait"], "wait_label": wait_label(best["wait"]), "mode": mode}


# ---------------- reception desk ----------------

def desk_info(t, resv_t, now, cfg):
    """Status of one table right now. resv_t = tonight's reservations on this table."""
    for r in resv_t:
        if r["status"] == "seated" and r["start"] <= now < r["start"] + r["dur"]:
            end = r["start"] + r["dur"]
            return {"state": "occ", "party": r["party"], "sub": "til " + short(end),
                    "aria": f"Seated: {r['name']} ({r['party']}) since {fmt(r['start'])}. Expected free about {fmt(end)}."}
    for r in resv_t:
        end = r["start"] + r["dur"]
        if r["status"] in ("seated", "done") and end <= now < end + cfg["buffer"]:
            return {"state": "clean", "sub": "resetting",
                    "aria": f"Being reset after {r['name']}. Ready by {fmt(end + cfg['buffer'])}."}
    upcoming = sorted([r for r in resv_t if r["status"] == "booked"], key=lambda r: r["start"])
    if upcoming:
        up = upcoming[0]
        if now > up["start"]:
            late = now - up["start"]
            return {"state": "late", "sub": f"late {late}m",
                    "aria": f"{up['name']} ({up['party']}) is {late} min late for {fmt(up['start'])}. "
                            f"Released at {fmt(up['start'] + cfg['grace'])} if no arrival."}
        if up["start"] - now <= cfg["hold"]:
            return {"state": "held", "sub": "held " + short(up["start"]),
                    "aria": f"Held for {up['name']} ({up['party']}) at {fmt(up['start'])}. Don't seat walk-ins here."}
        last = up["start"] - cfg["buffer"] - dur_for(t["seats"], cfg)
        tail = f"Walk-ins OK if seated by {fmt(last)}." if last >= now else "Only a quick walk-in fits before then."
        return {"state": "free", "sub": "res " + short(up["start"]),
                "aria": f"Free now. Reserved for {up['name']} at {fmt(up['start'])}. {tail}"}
    return {"state": "free", "sub": "free", "aria": "Free for the rest of the evening."}


def risk_score(party, days_ahead, occasion, channel):
    """Simple, explainable no-show risk (0-100)."""
    score = 25
    factors = ["base risk (10)", "first-time guest (+15)"]
    if party >= 5:
        score += 20
        factors.append("large party (+20)")
    if days_ahead >= 3:
        score += 15
        factors.append("booked 3+ days ahead (+15)")
    if occasion:
        score -= 10
        factors.append("special occasion (−10)")
    return max(0, min(100, score)), factors


def transition(r, now, cfg):
    """Status change caused by the clock moving to `now`, or None."""
    if r["status"] == "seated" and now >= r["start"] + r["dur"]:
        return "done"
    if r["status"] == "booked" and now > r["start"] + cfg["grace"]:
        return "no_show"
    return None
