"""Demo data for Aurelia, Cucina Italiana (fictional), Pune. Friday 11 Dec 2026, clock starts at 8:10 PM.

Run:  python seed.py      (wipes and re-seeds smartseat.db)
"""
from datetime import date, timedelta

from engine import DEFAULTS, dur_for
from models import (DiningTable, Event, Reservation, Setting, TableJoin, WaitlistEntry,
                    make_session_factory, put_setting)

DEMO_DATE = date(2026, 12, 11)

TABLES = [
    (1, "T1", 2, "Window", "r", 110, 110), (2, "T2", 2, "Window", "s", 235, 110),
    (3, "T3", 4, "Window", "s", 375, 110), (4, "T4", 4, "Window", "s", 520, 110),
    (5, "T5", 2, "Window", "r", 650, 110), (6, "T6", 4, "Main room", "r", 140, 300),
    (7, "T7", 6, "Main room", "l", 335, 300), (8, "T8", 4, "Main room", "s", 545, 300),
    (9, "T9", 2, "Main room", "r", 140, 450), (10, "T10", 4, "Main room", "s", 335, 450),
    (11, "T11", 6, "Main room", "l", 545, 450), (12, "T12", 4, "Terrace", "r", 860, 130),
    (13, "T13", 6, "Terrace", "l", 860, 300), (14, "T14", 2, "Terrace", "r", 860, 460),
]
JOINS = [(2, 3), (9, 10), (8, 11)]

H = lambda h, m=0: h * 60 + m
# (table, day offset, start, party, name, status, channel, risk)
BOOKINGS = [
    (1, 0, H(19, 30), 2, "Kulkarni", "seated", "phone", 15), (3, 0, H(19), 4, "Patil", "seated", "web", 20),
    (6, 0, H(19, 45), 3, "Nair", "seated", "whatsapp", 25), (8, 0, H(19, 15), 4, "Fernandes", "seated", "phone", 10),
    (10, 0, H(19, 50), 4, "Bhosale", "seated", "web", 30), (12, 0, H(19, 40), 4, "Gupta", "seated", "phone", 15),
    (13, 0, H(19, 20), 5, "Menon", "seated", "web", 35),
    (7, 0, H(20, 30), 6, "Kapoor", "booked", "web", 60), (11, 0, H(21), 5, "Mehta", "booked", "whatsapp", 45),
    (4, 0, H(20, 45), 4, "Iyer", "booked", "phone", 20), (9, 0, H(21, 15), 2, "D'Souza", "booked", "web", 30),
    (14, 0, H(20, 20), 2, "Rao", "booked", "whatsapp", 40), (2, 0, H(21, 30), 2, "Shah", "booked", "phone", 15),
    (3, 1, H(20), 4, "Joshi", "booked", "web", 25), (7, 1, H(20, 30), 6, "Chopra", "booked", "phone", 50),
    (1, 1, H(19, 30), 2, "Sen", "booked", "web", 20), (12, 2, H(20), 4, "Pillai", "booked", "whatsapp", 30),
    (13, 5, H(21), 6, "Agarwal", "booked", "web", 55),
]
QUEUE = [  # name, party, joined, eta, remote
    ("Sharma", 5, H(19, 52), H(19, 52), False),
    ("Khan", 2, H(20, 4), H(20, 4), False),
    ("Verma", 4, H(20), H(20, 30), True),
]
EVENTS = [
    (H(19, 52), "queue.joined", "Sharma (5) joined the walk-in queue at the door."),
    (H(19, 58), "reservation.reconfirmed", "Mehta (5) reconfirmed on WhatsApp for 9:00 PM."),
    (H(20), "queue.joined", "Verma (4) joined the queue from the Live wait page, arriving about 8:30 PM."),
    (H(20, 2), "reservation.no_reply", "Kapoor (6), 8:30 PM, hasn't replied to the reconfirmation yet."),
]


def seed(s):
    for model in (Event, WaitlistEntry, Reservation, TableJoin, DiningTable, Setting):
        s.query(model).delete()
    today = DEMO_DATE.isoformat()
    for tid, label, seats, zone, shape, x, y in TABLES:
        s.add(DiningTable(id=tid, label=label, seats=seats, zone=zone, shape=shape, x=x, y=y))
    for a, b in JOINS:
        s.add(TableJoin(table_a=a, table_b=b))
    for i, (tid, day, start, party, name, status, ch, risk) in enumerate(BOOKINGS, 1):
        s.add(Reservation(code=f"AUR-{4100 + i}", name=name, phone="", party=party,
                          service_date=(DEMO_DATE + timedelta(days=day)).isoformat(), start_min=start,
                          dur_min=dur_for(party, DEFAULTS), table_id=tid, channel=ch, status=status, risk_score=risk))
    for name, party, joined, eta, remote in QUEUE:
        s.add(WaitlistEntry(name=name, party=party, service_date=today, joined_min=joined, eta_min=eta, remote=remote,
                            channel="live_wait_page" if remote else "in_person"))
    for ts, typ, msg in EVENTS:
        s.add(Event(service_date=today, ts_min=ts, type=typ, message=msg))
    put_setting(s, "config", DEFAULTS)
    put_setting(s, "clock", {"date": today, "now": H(20, 10)})
    put_setting(s, "restaurant", {"name": "Aurelia", "tagline": "Cucina Italiana · Pune", "phone": "+91 20 4000 1234"})
    put_setting(s, "ai", None)
    put_setting(s, "last_new", None)
    s.commit()


if __name__ == "__main__":
    Session, path = make_session_factory()
    with Session() as s:
        seed(s)
    print(f"Seeded demo data into {path}")
