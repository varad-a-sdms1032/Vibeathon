"""SmartSeat API: Flask + SQLite + Server-Sent Events.

Run:  python app.py          -> http://localhost:5000  (and http://<your-LAN-IP>:5000 from a phone)
"""
import json
import os
import random
import re
import socket
import threading
from datetime import date, timedelta

from flask import Flask, Response, jsonify, request, send_from_directory

import engine as E
from models import (DiningTable, Event, Reservation, WaitlistEntry, get_setting, make_session_factory,
                    put_setting)
from seed import seed

FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")


class ApiError(Exception):
    def __init__(self, msg, status=400, **extra):
        super().__init__(msg)
        self.msg, self.status, self.extra = msg, status, extra


class Broker:
    """Tiny pub/sub for SSE. Clients get the latest change and refetch what they show."""

    def __init__(self):
        self.cv = threading.Condition()
        self.version = 0
        self.last = {}

    def publish(self, kind, **data):
        with self.cv:
            self.version += 1
            self.last = {"v": self.version, "kind": kind, **data}
            self.cv.notify_all()

    def stream(self):
        seen = self.version
        yield f"data: {json.dumps({'v': seen, 'kind': 'hello'})}\n\n"
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.version != seen, timeout=15)
                changed = self.version != seen
                msg = self.last
                seen = self.version
            yield f"data: {json.dumps(msg)}\n\n" if changed else ": ping\n\n"


def create_app(db_path=None):
    app = Flask(__name__, static_folder=None)
    Session, path = make_session_factory(db_path)
    app.config["DB_PATH"] = path
    write_lock = threading.RLock()  # one writer at a time: no double bookings
    broker = Broker()
    app.broker = broker

    with Session() as s:
        if not s.query(DiningTable).count():
            seed(s)

    # ---------------- helpers ----------------
    def ctx(s):
        cfg = get_setting(s, "config", E.DEFAULTS)
        clock = get_setting(s, "clock")
        tables = [dict(id=t.id, n=t.label, label=t.label, seats=t.seats, zone=t.zone, sh=t.shape, x=t.x, y=t.y)
                  for t in s.query(DiningTable).order_by(DiningTable.id)]
        return cfg, clock, tables

    def rdict(r):
        return dict(id=r.id, code=r.code, name=r.name, party=r.party, date=r.service_date, start=r.start_min,
                    dur=r.dur_min, table_id=r.table_id, status=r.status, channel=r.channel, risk=r.risk_score,
                    occasion=r.occasion, note=r.notes)

    def qdict(q):
        return dict(id=q.id, name=q.name, party=q.party, joined=q.joined_min, eta=q.eta_min, remote=q.remote,
                    status=q.status)

    def resv_on(s, d):
        return [rdict(r) for r in s.query(Reservation).filter(Reservation.service_date == d)]

    def queue_today(s, d):
        return [qdict(q) for q in s.query(WaitlistEntry).filter(WaitlistEntry.service_date == d)]

    def walkin_model(s, cfg, clock, tables):
        return E.place_queue(tables, resv_on(s, clock["date"]), queue_today(s, clock["date"]), clock["now"], cfg)

    def waits(s, cfg, clock, tables):
        V, _ = walkin_model(s, cfg, clock, tables)
        return {p: E.wait_at(tables, V, p, clock["now"], cfg) for p in (2, 4)}

    def covers(s, d):
        return sum(r.party for r in s.query(Reservation).filter(
            Reservation.service_date == d, Reservation.channel != "walkin",
            Reservation.status.in_(("booked", "seated", "done"))))

    def log(s, clock, typ, msg, **payload):
        s.add(Event(service_date=clock["date"], ts_min=clock["now"], type=typ, message=msg,
                    payload=json.dumps(payload)))

    def date_info(d, today):
        dt = date.fromisoformat(d)
        off = (dt - date.fromisoformat(today)).days
        return {"date": d, "offset": off, "wd": "Tonight" if off == 0 else dt.strftime("%a"),
                "dm": f"{dt.day} {dt.strftime('%b')}", "long": f"{dt.strftime('%A')} {dt.day} {dt.strftime('%B')}"}

    def ser_res(r, tables, today, cfg):
        t = next(t for t in tables if t["id"] == r.table_id)
        di = date_info(r.service_date, today)
        return {"code": r.code, "name": r.name, "party": r.party, "date": r.service_date, "date_long": di["long"],
                "day_label": di["wd"], "time": r.start_min, "time_label": E.fmt(r.start_min), "status": r.status,
                "table": {"id": t["id"], "label": t["label"], "zone": t["zone"], "seats": t["seats"]},
                "occasion": r.occasion, "note": r.notes, "channel": r.channel, "risk": r.risk_score,
                "grace_min": cfg["grace"]}

    def wait_lines(before, after, cov_before, cov_after):
        chg = lambda a, c: f"{E.wait_label(c)} (no change)" if a == c else f"{E.wait_label(a)} → {E.wait_label(c)}"
        return [f"Walk-in wait for 2: {chg(before[2], after[2])}", f"Walk-in wait for 4: {chg(before[4], after[4])}",
                f"Covers booked tonight: {cov_before} → {cov_after}"]

    def opportunities(s, cfg, clock, tables):
        _, res = walkin_model(s, cfg, clock, tables)
        lines = []
        for q in s.query(WaitlistEntry).filter(WaitlistEntry.service_date == clock["date"],
                                               WaitlistEntry.status == "waiting"):
            p = res.get(q.id)
            if p and p["t"] is not None and p["t"] <= clock["now"] and q.eta_min <= clock["now"]:
                lbl = next(t["label"] for t in tables if t["id"] == p["table"])
                lines.append(f"Opportunity: seat {q.name} ({q.party}) at {lbl} now. Waiting {clock['now'] - q.joined_min} min.")
        return lines

    def body():
        return request.get_json(silent=True) or {}

    def int_arg(name, default=None, lo=None, hi=None, src=None):
        src = request.args if src is None else src
        v = src.get(name, default)
        try:
            v = int(v)
        except (TypeError, ValueError):
            raise ApiError(f"'{name}' must be a whole number.")
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            raise ApiError(f"'{name}' must be between {lo} and {hi}.")
        return v

    @app.errorhandler(ApiError)
    def _api_error(e):
        return jsonify({"error": e.msg, **e.extra}), e.status

    @app.errorhandler(404)
    def _nf(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found."}), 404
        return e

    @app.errorhandler(Exception)
    def _err(e):
        if hasattr(e, "code") and hasattr(e, "get_response"):
            return e
        app.logger.exception(e)
        return jsonify({"error": "Something went wrong on the server."}), 500

    # ---------------- pages ----------------
    @app.get("/")
    def index():
        return send_from_directory(FRONTEND, "index.html")

    @app.get("/<path:p>")
    def static_files(p):
        return send_from_directory(FRONTEND, p)

    # ---------------- meta, clock, settings ----------------
    @app.get("/api/health")
    def health():
        return {"ok": True, "db": os.path.basename(app.config["DB_PATH"])}

    @app.get("/api/meta")
    def meta():
        with Session() as s:
            cfg, clock, tables = ctx(s)
            d0 = date.fromisoformat(clock["date"])
            dates = [date_info((d0 + timedelta(days=i)).isoformat(), clock["date"]) for i in range(7)]
            return {"restaurant": get_setting(s, "restaurant"), "tables": tables, "dates": dates,
                    "slots": E.slots(cfg), "config": cfg, "clock": {**clock, "label": E.fmt(clock["now"])},
                    "lan_urls": lan_urls(request.host)}

    @app.get("/api/clock")
    def get_clock():
        with Session() as s:
            c = get_setting(s, "clock")
            return {**c, "label": E.fmt(c["now"])}

    @app.post("/api/clock/step")
    def clock_step():
        minutes = int_arg("minutes", 15, 1, 120, body())
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            if clock["now"] + minutes > 24 * 60 - 1:
                raise ApiError("The demo evening ends at midnight.", 409)
            clock["now"] += minutes
            put_setting(s, "clock", clock)
            for r in s.query(Reservation).filter(Reservation.service_date == clock["date"]):
                new = E.transition(rdict(r), clock["now"], cfg)
                if not new:
                    continue
                r.status = new
                lbl = next(t["label"] for t in tables if t["id"] == r.table_id)
                if new == "done":
                    log(s, clock, "table.finished", f"{r.name} finished at {lbl}. Table being reset.")
                else:
                    log(s, clock, "reservation.no_show", f"No-show: {r.name} ({r.party}). {lbl} released to walk-ins.")
            s.commit()
            broker.publish("clock", now=clock["now"])
            return {**clock, "label": E.fmt(clock["now"])}

    @app.post("/api/clock/set")
    def clock_set():
        b = body()
        now = int_arg("now", None, 17 * 60, 24 * 60 - 1, b)
        with write_lock, Session() as s:
            clock = get_setting(s, "clock")
            clock["now"] = now
            put_setting(s, "clock", clock)
            s.commit()
        broker.publish("clock", now=now)
        return {**clock, "label": E.fmt(now)}

    @app.get("/api/settings")
    def get_settings():
        with Session() as s:
            return get_setting(s, "config", E.DEFAULTS)

    @app.put("/api/settings")
    def put_settings():
        b = body()
        with write_lock, Session() as s:
            cfg = get_setting(s, "config", E.DEFAULTS)
            for k in ("buffer", "hold", "grace", "book_lead"):
                if k in b:
                    cfg[k] = int_arg(k, None, 0, 120, b)
            if "dining" in b:
                for k in ("2", "4", "6"):
                    if k in b["dining"]:
                        cfg["dining"][k] = int_arg(k, None, 30, 240, b["dining"])
            put_setting(s, "config", cfg)
            s.commit()
        broker.publish("settings")
        return cfg

    @app.post("/api/demo/reset")
    def reset():
        with write_lock, Session() as s:
            seed(s)
        broker.publish("reset")
        return {"ok": True}

    # ---------------- guest: availability + reservations ----------------
    def check_party(p, cfg):
        if p > cfg["max_party_online"]:
            raise ApiError("For 7 or more guests, please call us so we can arrange the room.", 422)

    @app.get("/api/availability")
    def availability():
        party = int_arg("party", 2, 1, 20)
        d = request.args.get("date", "")
        with Session() as s:
            cfg, clock, tables = ctx(s)
            check_party(party, cfg)
            check_date(d, clock)
            st = E.slot_states(tables, resv_on(s, d), party, d, clock["date"], clock["now"], cfg)
            return {"party": party, "date": d, "slots": st, "open_count": sum(x["open"] for x in st),
                    "dining_text": E.dur_text(E.dur_for(party, cfg))}

    def check_date(d, clock):
        try:
            dt = date.fromisoformat(d)
        except ValueError:
            raise ApiError("'date' must look like 2026-12-11.")
        off = (dt - date.fromisoformat(clock["date"])).days
        if off < 0 or off > 6:
            raise ApiError("Bookings are open for tonight and the next 6 days.", 422)

    @app.get("/api/availability/tables")
    def availability_tables():
        party = int_arg("party", 2, 1, 20)
        t0 = int_arg("time", None, 0, 24 * 60)
        d = request.args.get("date", "")
        with Session() as s:
            cfg, clock, tables = ctx(s)
            check_party(party, cfg)
            check_date(d, clock)
            if E.slot_past(d, clock["date"], clock["now"], t0, cfg):
                raise ApiError("That time has passed or is too soon to book online.", 422)
            return {"tables": E.table_states(tables, resv_on(s, d), party, d, t0, cfg)}

    @app.post("/api/reservations")
    def create_reservation():
        b = body()
        name = str(b.get("name", "")).strip()[:80]
        phone = re.sub(r"\D", "", str(b.get("phone", "")))[:15]
        party = int_arg("party", None, 1, 20, b)
        t0 = int_arg("time", None, 0, 24 * 60, b)
        table_id = int_arg("table_id", None, 1, 999, b)
        d = str(b.get("date", ""))
        channel = b.get("channel", "web") if b.get("channel") in ("web", "phone", "whatsapp", "voice") else "web"
        occ = str(b.get("occasion", "")).strip()[:30]
        note = str(b.get("note", "")).strip()[:300]
        if len(name) < 2:
            raise ApiError("Please add the name for the booking.", 422, field="name")
        if len(phone) < 8:
            raise ApiError("Please add a phone number so we can reach you.", 422, field="phone")
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            check_party(party, cfg)
            check_date(d, clock)
            if t0 not in E.slots(cfg):
                raise ApiError("Please choose one of the listed times.", 422)
            if E.slot_past(d, clock["date"], clock["now"], t0, cfg):
                raise ApiError("That time has passed or is too soon to book online.", 409)
            t = next((t for t in tables if t["id"] == table_id), None)
            if not t:
                raise ApiError("That table doesn't exist.", 404)
            if not E.fits(t["seats"], party):
                raise ApiError(f"{t['label']} isn't suited to a party of {party}.", 422)
            today = d == clock["date"]
            before = waits(s, cfg, clock, tables) if today else None
            cov_before = covers(s, clock["date"])
            if E.table_busy(resv_on(s, d), table_id, d, t0, E.dur_for(party, cfg), cfg):
                raise ApiError(f"{t['label']} was just taken. Please pick another table.", 409, field="table")
            days_ahead = (date.fromisoformat(d) - date.fromisoformat(clock["date"])).days
            risk, factors = E.risk_score(party, days_ahead, occ, channel)
            code = new_code(s)
            r = Reservation(code=code, name=name, phone=phone, party=party, service_date=d, start_min=t0,
                            dur_min=E.dur_for(party, cfg), table_id=table_id, channel=channel, status="booked",
                            risk_score=risk, occasion=occ, notes=note)
            s.add(r)
            s.flush()
            di = date_info(d, clock["date"])
            when = "tonight" if today else f"{di['wd']} {di['dm']}"
            if today:
                lines = [f"{t['label']} ({t['zone']}, {t['seats']} seats) reserved for {name} ({party}) at {E.fmt(t0)}."]
                hs = t0 - cfg["hold"]
                lines.append(f"Hold starts now: keep {t['label']} free until they arrive." if hs <= clock["now"]
                             else f"Hold starts at {E.fmt(hs)}.")
                last = t0 - cfg["buffer"] - E.dur_for(t["seats"], cfg)
                lines.append(f"Last walk-in seating at {t['label']}: {E.fmt(last)} (a party of {t['seats']} needs about "
                             f"{E.dur_for(t['seats'], cfg)} min)." if last >= clock["now"]
                             else f"No full-length walk-in fits at {t['label']} before this booking.")
                lines += wait_lines(before, waits(s, cfg, clock, tables), cov_before, covers(s, clock["date"]))
            else:
                lines = [f"{t['label']} reserved for {name} ({party}) on {di['long']} at {E.fmt(t0)}.",
                         "No effect on tonight's floor or walk-in waits."]
            put_setting(s, "ai", {"head": f"New booking: {name}, {party} at {E.fmt(t0)}" + ("" if today else f", {di['wd']} {di['dm']}"),
                                  "lines": lines, "ops": [], "risk_factors": factors})
            put_setting(s, "last_new", {"id": r.id, "date": d})
            log(s, clock, "reservation.created", f"New {channel} booking: {name} ({party}), {t['label']}, {when} {E.fmt(t0)}.",
                code=code)
            s.commit()
            out = ser_res(r, tables, clock["date"], cfg)
        broker.publish("reservation.created", code=code, table_id=table_id, date=d,
                       toast={"title": "New web reservation",
                              "text": f"{name} · {party} guests · {t['label']} · {'Tonight' if today else di['wd']} {E.fmt(t0)}"})
        return {"reservation": out}, 201

    def new_code(s):
        while True:
            code = f"AUR-{random.randint(5000, 9999)}"
            if not s.query(Reservation).filter_by(code=code).first():
                return code

    def get_res(s, code):
        r = s.query(Reservation).filter_by(code=code.upper()).first()
        if not r:
            raise ApiError("We couldn't find that booking code.", 404)
        return r

    @app.get("/api/reservations/<code>")
    def read_reservation(code):
        with Session() as s:
            cfg, clock, tables = ctx(s)
            return {"reservation": ser_res(get_res(s, code), tables, clock["date"], cfg)}

    @app.post("/api/reservations/<code>/cancel")
    def cancel_reservation(code):
        by = "guest" if body().get("by") == "guest" else "desk"
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            r = get_res(s, code)
            if r.status != "booked":
                raise ApiError("Only upcoming bookings can be cancelled.", 409)
            today = r.service_date == clock["date"]
            before = waits(s, cfg, clock, tables) if today else None
            cov_before = covers(s, clock["date"])
            r.status = "cancelled"
            s.flush()
            lbl = next(t["label"] for t in tables if t["id"] == r.table_id)
            if today:
                lines = [f"{lbl} is open again from {E.fmt(max(clock['now'], r.start_min))}."]
                lines += wait_lines(before, waits(s, cfg, clock, tables), cov_before, covers(s, clock["date"]))
                ops = opportunities(s, cfg, clock, tables)
            else:
                lines, ops = ["Future booking cancelled. No effect on tonight's floor."], []
            put_setting(s, "ai", {"head": f"Cancelled: {r.name}, {r.party} at {E.fmt(r.start_min)}", "lines": lines, "ops": ops})
            log(s, clock, "reservation.cancelled",
                f"{r.name} ({r.party}) {'cancelled online' if by == 'guest' else 'cancelled by the desk'}. {lbl} released.")
            s.commit()
            out = ser_res(r, tables, clock["date"], cfg)
        broker.publish("reservation.cancelled", code=r.code, table_id=r.table_id,
                       toast={"title": "Reservation cancelled", "text": f"{r.name} · {lbl} · {E.fmt(r.start_min)}"} if by == "guest" else None)
        return {"reservation": out}

    @app.post("/api/reservations/<code>/seat")
    def seat_reservation(code):
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            r = get_res(s, code)
            if r.status != "booked" or r.service_date != clock["date"]:
                raise ApiError("Only tonight's upcoming bookings can be seated.", 409)
            r.status, r.start_min = "seated", clock["now"]
            lbl = next(t["label"] for t in tables if t["id"] == r.table_id)
            log(s, clock, "reservation.seated", f"{r.name} ({r.party}) seated at {lbl}.")
            s.commit()
        broker.publish("reservation.seated", code=code, table_id=r.table_id)
        return {"ok": True}

    # ---------------- walk-ins: live wait + queue ----------------
    @app.get("/api/wait")
    def wait():
        party = int_arg("party", 2, 1, 6)
        travel = int_arg("travel", 20, 0, 180)
        arrive = request.args.get("arrive")
        arrive = int(arrive) if arrive and arrive.isdigit() else None
        with Session() as s:
            cfg, clock, tables = ctx(s)
            V, _ = walkin_model(s, cfg, clock, tables)
            now = clock["now"]
            w_now = E.wait_at(tables, V, party, now, cfg)
            fc = E.forecast(tables, V, party, travel, now, cfg)
            plan = E.plan_visit(fc, travel, now, arrive)
            ln_arr = now + travel
            ln = E.wait_at(tables, V, party, ln_arr, cfg)
            saved = (ln - plan["wait"]) if plan and ln is not None else None
            ahead = s.query(WaitlistEntry).filter(WaitlistEntry.service_date == clock["date"],
                                                  WaitlistEntry.status == "waiting").count()
            return {"clock": {**clock, "label": E.fmt(now)}, "party": party, "travel": travel,
                    "now": {"wait": w_now, "label": E.wait_label(w_now)}, "ahead": ahead,
                    "closed": now >= cfg["last_seating"], "last_seating_label": E.fmt(cfg["last_seating"]),
                    "forecast": fc, "plan": plan,
                    "leave_now": {"arrive": ln_arr, "arrive_label": E.fmt(ln_arr), "wait": ln, "label": E.wait_label(ln)},
                    "saved_min": saved}

    def ser_q(s, q, cfg, clock, tables):
        _, res = walkin_model(s, cfg, clock, tables)
        p = res.get(q.id, {})
        t = next((t for t in tables if t["id"] == p.get("table")), None)
        ready = p.get("t")
        return {"id": q.id, "name": q.name, "party": q.party, "status": q.status, "remote": q.remote,
                "joined": q.joined_min, "eta": q.eta_min, "eta_label": E.fmt(q.eta_min), "pos": p.get("pos"),
                "ready_at": ready, "ready_label": E.fmt(ready) if ready is not None else None,
                "ready_now": ready is not None and ready <= clock["now"], "table": t["label"] if t else None,
                "waiting_min": clock["now"] - q.joined_min}

    @app.post("/api/queue")
    def join_queue():
        b = body()
        name = str(b.get("name", "")).strip()[:80]
        phone = re.sub(r"\D", "", str(b.get("phone", "")))[:15]
        party = int_arg("party", None, 1, 6, b)
        remote = b.get("remote", True) is not False
        if len(name) < 2:
            raise ApiError("Please add your name.", 422, field="name")
        if len(phone) < 8:
            raise ApiError("Please add a phone number so we can message you.", 422, field="phone")
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            if clock["now"] >= cfg["last_seating"]:
                raise ApiError("The kitchen has closed for walk-ins tonight.", 409)
            eta = int_arg("eta", clock["now"], clock["now"], cfg["last_seating"], b)
            before = waits(s, cfg, clock, tables)
            q = WaitlistEntry(name=name, phone=phone, party=party, service_date=clock["date"], joined_min=clock["now"],
                              eta_min=eta if remote else clock["now"], remote=remote,
                              channel="live_wait_page" if remote else "in_person")
            s.add(q)
            s.flush()
            out = ser_q(s, q, cfg, clock, tables)
            after = waits(s, cfg, clock, tables)
            put_setting(s, "ai", {"head": f"Queue: {name}, {party} arriving {E.fmt(q.eta_min)}",
                                  "lines": [f"Expected table ready {out['ready_label'] or 'later tonight'}"
                                            + (f" at {out['table']}." if out['table'] else "."),
                                            *wait_lines(before, after, covers(s, clock['date']), covers(s, clock['date']))[:2]],
                                  "ops": []})
            log(s, clock, "queue.joined", f"{name} ({party}) joined the queue "
                + (f"from the Live wait page, arriving about {E.fmt(q.eta_min)}." if remote else "at the door."))
            s.commit()
        broker.publish("queue.joined", id=q.id, toast={"title": "Remote guest joined the queue",
                                                         "text": f"{name} · {party} guests · arriving {E.fmt(q.eta_min)}"})
        return {"entry": out}, 201

    def get_q(s, qid):
        q = s.get(WaitlistEntry, qid)
        if not q:
            raise ApiError("That queue entry doesn't exist.", 404)
        return q

    @app.get("/api/queue")
    def list_queue():
        with Session() as s:
            cfg, clock, tables = ctx(s)
            qs = s.query(WaitlistEntry).filter(WaitlistEntry.service_date == clock["date"],
                                               WaitlistEntry.status == "waiting").order_by(WaitlistEntry.joined_min)
            return {"queue": [ser_q(s, q, cfg, clock, tables) for q in qs]}

    @app.get("/api/queue/<int:qid>")
    def read_queue(qid):
        with Session() as s:
            cfg, clock, tables = ctx(s)
            return {"entry": ser_q(s, get_q(s, qid), cfg, clock, tables)}

    @app.post("/api/queue/<int:qid>/leave")
    def leave_queue(qid):
        by = "guest" if body().get("by") == "guest" else "desk"
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            q = get_q(s, qid)
            if q.status != "waiting":
                raise ApiError("This party is no longer waiting.", 409)
            q.status = "left"
            log(s, clock, "queue.left", f"{q.name} ({q.party}) " + ("left the queue from the Live wait page." if by == "guest"
                                                                     else "removed from the queue."))
            s.commit()
        broker.publish("queue.left", id=qid)
        return {"ok": True}

    @app.post("/api/queue/<int:qid>/seat")
    def seat_queue(qid):
        with write_lock, Session() as s:
            cfg, clock, tables = ctx(s)
            q = get_q(s, qid)
            if q.status != "waiting":
                raise ApiError("This party is no longer waiting.", 409)
            p = ser_q(s, q, cfg, clock, tables)
            if not p["ready_now"]:
                raise ApiError(f"No suitable table is free for {q.name} yet.", 409)
            tid = next(t["id"] for t in tables if t["label"] == p["table"])
            s.add(Reservation(code=f"WALK-{q.id}", name=q.name, phone=q.phone, party=q.party, service_date=clock["date"],
                              start_min=clock["now"], dur_min=E.dur_for(q.party, cfg), table_id=tid, channel="walkin",
                              status="seated", risk_score=0))
            q.status = "seated"
            put_setting(s, "ai", None)
            log(s, clock, "queue.seated", f"Walk-in {q.name} ({q.party}) seated at {p['table']} after {p['waiting_min']} min.")
            s.commit()
        broker.publish("queue.seated", id=qid, table_id=tid)
        return {"ok": True}

    # ---------------- reception desk snapshot ----------------
    @app.get("/api/host/snapshot")
    def snapshot():
        with Session() as s:
            cfg, clock, tables = ctx(s)
            today, now = clock["date"], clock["now"]
            rt = resv_on(s, today)
            V, qres = walkin_model(s, cfg, clock, tables)
            last_new = get_setting(s, "last_new") or {}
            infos = []
            for t in tables:
                i = E.desk_info(t, [r for r in rt if r["table_id"] == t["id"]], now, cfg)
                i["id"] = t["id"]
                i["isnew"] = last_new.get("date") == today and any(r["id"] == last_new.get("id") and r["table_id"] == t["id"] for r in rt)
                infos.append(i)
            booked_tonight = [r for r in rt if r["channel"] != "walkin" and r["status"] in ("booked", "seated", "done")]
            w2, w4 = E.wait_at(tables, V, 2, now, cfg), E.wait_at(tables, V, 4, now, cfg)
            kpis = [
                {"label": "Reservations tonight", "value": str(len(booked_tonight)),
                 "sub": f"{sum(r['status'] == 'booked' for r in booked_tonight)} still to arrive"},
                {"label": "Covers booked", "value": str(sum(r["party"] for r in booked_tonight)), "sub": "guests tonight"},
                {"label": "Tables in use", "value": f"{sum(i['state'] == 'occ' for i in infos)} / {len(tables)}",
                 "sub": f"{sum(i['state'] == 'held' for i in infos)} held for bookings"},
                {"label": "Walk-in wait", "value": E.wait_label(w2), "sub": f"for 2 · for 4: {E.wait_label(w4)}"},
            ]
            qs = s.query(WaitlistEntry).filter(WaitlistEntry.service_date == today,
                                               WaitlistEntry.status == "waiting").order_by(WaitlistEntry.joined_min)
            queue = [ser_q(s, q, cfg, clock, tables) for q in qs]
            ups = s.query(Reservation).filter(Reservation.status == "booked", Reservation.service_date >= today) \
                .order_by(Reservation.service_date, Reservation.start_min)
            lbl = {t["id"]: t["label"] for t in tables}
            upcoming = [{"code": r.code, "name": r.name, "party": r.party, "time_label": E.fmt(r.start_min),
                         "day": date_info(r.service_date, today)["wd"], "today": r.service_date == today,
                         "table": lbl[r.table_id], "channel": r.channel, "risk": r.risk_score, "occasion": r.occasion,
                         "note": r.notes, "isnew": r.id == last_new.get("id")} for r in ups]
            rows = [{"table_id": t["id"], "label": t["label"], "seats": t["seats"], "zone": t["zone"],
                     "bars": [{"name": r["name"], "party": r["party"], "start": r["start"], "dur": r["dur"],
                               "status": r["status"], "isnew": r["id"] == last_new.get("id"),
                               "title": f"{r['name']} · {r['party']} · {E.fmt(r['start'])}–{E.fmt(r['start'] + r['dur'])}"}
                              for r in rt if r["table_id"] == t["id"] and r["status"] != "cancelled"]} for t in tables]
            ai = get_setting(s, "ai")
            if not ai:
                khan = next((q for q in queue if q["ready_now"]), None)
                lines = ["Kapoor (6) at 8:30 PM hasn't reconfirmed. Risk is high, so watch the grace period."]
                if khan:
                    lines.append(f"Seat {khan['name']} ({khan['party']}) at {khan['table']} now.")
                lines.append("When a guest books or joins the queue online, its effect shows here.")
                ai = {"head": "Floor is steady", "lines": lines, "ops": [], "idle": True}
            feed = [{"t": e.ts_min, "label": E.fmt(e.ts_min), "text": e.message} for e in
                    s.query(Event).filter(Event.service_date == today).order_by(Event.id.desc()).limit(10)]
            return {"clock": {**clock, "label": E.fmt(now)}, "kpis": kpis, "tables": infos, "ai": ai, "queue": queue,
                    "upcoming": upcoming, "timeline": {"start": 19 * 60, "width": 300, "now": now, "rows": rows},
                    "feed": feed}

    @app.get("/api/events")
    def events():
        with Session() as s:
            clock = get_setting(s, "clock")
            ev = s.query(Event).filter(Event.service_date == clock["date"]).order_by(Event.id.desc()).limit(50)
            return {"events": [{"t": e.ts_min, "type": e.type, "text": e.message} for e in ev]}

    @app.get("/api/events/stream")
    def stream():
        return Response(broker.stream(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app


def lan_urls(host_header):
    port = host_header.split(":")[1] if ":" in host_header else "80"
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return [f"http://{ip}:{port}" for ip in sorted(ips) if not ip.startswith("127.")]


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app = create_app()
    print(f"\n  SmartSeat running:  http://localhost:{port}")
    for u in lan_urls(f"x:{port}"):
        print(f"  On your phone (same Wi-Fi):  {u}")
    print()
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)
