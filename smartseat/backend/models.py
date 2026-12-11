import json
import os

from sqlalchemy import Boolean, Integer, String, Text, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class DiningTable(Base):
    __tablename__ = "tables"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(8))
    seats: Mapped[int] = mapped_column(Integer)
    zone: Mapped[str] = mapped_column(String(20))       # Window / Main room / Terrace
    shape: Mapped[str] = mapped_column(String(1))       # r round, s square, l long
    x: Mapped[int] = mapped_column(Integer)             # floor-plan position (1000 x 620 plan)
    y: Mapped[int] = mapped_column(Integer)
    rotation: Mapped[int] = mapped_column(Integer, default=0)


class TableJoin(Base):
    __tablename__ = "table_joins"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    table_a: Mapped[int] = mapped_column(Integer)
    table_b: Mapped[int] = mapped_column(Integer)


class Reservation(Base):
    __tablename__ = "reservations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(20), default="")
    party: Mapped[int] = mapped_column(Integer)
    service_date: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD
    start_min: Mapped[int] = mapped_column(Integer)                     # minutes from midnight
    dur_min: Mapped[int] = mapped_column(Integer)
    table_id: Mapped[int] = mapped_column(Integer, index=True)
    channel: Mapped[str] = mapped_column(String(12), default="web")    # web / phone / whatsapp / voice / walkin
    status: Mapped[str] = mapped_column(String(12), default="booked")  # booked / seated / done / cancelled / no_show
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    occasion: Mapped[str] = mapped_column(String(30), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class WaitlistEntry(Base):
    __tablename__ = "waitlist"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(20), default="")
    party: Mapped[int] = mapped_column(Integer)
    service_date: Mapped[str] = mapped_column(String(10))
    joined_min: Mapped[int] = mapped_column(Integer)
    eta_min: Mapped[int] = mapped_column(Integer)
    remote: Mapped[bool] = mapped_column(Boolean, default=False)
    channel: Mapped[str] = mapped_column(String(16), default="in_person")  # in_person / live_wait_page
    status: Mapped[str] = mapped_column(String(12), default="waiting")     # waiting / seated / left


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service_date: Mapped[str] = mapped_column(String(10))
    ts_min: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    payload: Mapped[str] = mapped_column(Text, default="{}")


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(Text)  # JSON


def make_session_factory(path=None):
    path = path or os.environ.get("SMARTSEAT_DB") or os.path.join(os.path.dirname(__file__), "smartseat.db")
    eng = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _pragmas(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(eng)
    return sessionmaker(bind=eng, expire_on_commit=False), path


def get_setting(s, key, default=None):
    row = s.get(Setting, key)
    return json.loads(row.value) if row else default


def put_setting(s, key, value):
    row = s.get(Setting, key)
    if row:
        row.value = json.dumps(value)
    else:
        s.add(Setting(key=key, value=json.dumps(value)))
