# SmartSeat: AI host for Aurelia, Cucina Italiana (hackathon demo)

SmartSeat helps a restaurant seat more walk-ins while keeping reserved tables ready on time, and tells guests the real wait **before** they leave home.

It has three screens, all live-synced through one small server:

| Page | Who | What it does |
|---|---|---|
| `/reserve.html` | Guest (phone) | Pick party size, date and time, then tap a table in the 3D dining room to book it |
| `/wait.html` | Guest (phone) | Live walk-in wait, best time to leave home, join the queue remotely |
| `/desk.html` | Host (laptop) | 3D floor, holds, walk-in queue, timeline, AI host notes, demo clock |
| `/` | Anyone | Demo hub with links and this computer's address for phones |

Everything runs offline on one laptop: Flask + SQLite, Server-Sent Events for live updates, three.js bundled locally. Fonts load from Google Fonts when online and fall back to system fonts when not.

## Run it

Needs Python 3.10+.

**macOS / Linux**
```bash
./run.sh
```

**Windows**
```bat
run.bat
```

**Or by hand**
```bash
pip install -r requirements.txt
cd backend
python seed.py      # optional: wipes and re-seeds the demo database
python app.py
```

Then open http://localhost:5000. The terminal also prints an address like `http://192.168.1.20:5000`. Open that on a phone on the same Wi-Fi to use the guest pages. (If the phone can't connect, allow Python through your firewall.)

The database is `backend/smartseat.db`. It is created and seeded automatically on first run. The **Reset demo** button on the desk restores the starting state.

## Run the tests

```bash
cd backend
python -m pytest -q
```

14 tests cover the engine (fit rules, overlap + reset buffer, queue order, forecast, held/late states, no-show clock) and the API (booking lands on the desk, double booking refused with 409, validation, cancel → opportunity, remote queue, seat walk-in, reset).

## Demo script (about 3 minutes)

The demo clock starts at **Friday 8:10 PM**.

1. Open the **desk** on the laptop. Point out the AI host card ("Kapoor hasn't reconfirmed", "Seat Khan at T5 now") and the walk-in queue.
2. On a phone, open **Reserve**. Choose 2 guests, 9:30, tap an open table in the 3D room, enter a name and phone, and reserve. The desk gets a toast, the camera glides to the table, the booking shows as **New**, and the AI host card explains the effect on holds and walk-in waits.
3. On the phone, open **Live wait**. Choose 20 min away and show "Leave at 8:55 PM, arrive 9:15, wait under 10 min" against "leave now, wait 40–50 min". Join the queue. The guest appears on the desk as **Remote** with an arrival time.
4. On the desk, cancel **Kapoor (8:30, party of 6)**. The AI host card shows an opportunity: *seat Sharma (5) at T7 now*. Press **Seat at T7** in the queue.
5. Press **+15 min** twice. Rao (8:20) passes the 15-minute grace period and is released as a no-show. Tables finish and show as being reset.
6. Press **Reset demo**.

## API

All JSON. Errors come back as `{"error": "friendly message"}` with a 4xx status.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Server check |
| GET | `/api/meta` | Restaurant, tables, bookable dates, slots, settings, clock, LAN URLs |
| GET | `/api/clock` | Demo clock |
| POST | `/api/clock/step` | `{minutes}`: move the clock; applies no-shows and finished tables |
| POST | `/api/clock/set` | `{now}`: set the clock (minutes from midnight) |
| GET / PUT | `/api/settings` | Cleaning buffer, hold window, grace period, dining times |
| POST | `/api/demo/reset` | Re-seed the demo |
| GET | `/api/availability?party&date` | Which times are open |
| GET | `/api/availability/tables?party&date&time` | Each table's state for that time: `avail` / `taken` / `unfit` |
| POST | `/api/reservations` | `{name, phone, party, date, time, table_id, occasion, note}` → `201`, or `409` if the table was just taken |
| GET | `/api/reservations/<code>` | Booking card |
| POST | `/api/reservations/<code>/cancel` | `{by: "guest" \| "desk"}` |
| POST | `/api/reservations/<code>/seat` | Host seats an arriving booking |
| GET | `/api/wait?party&travel&arrive` | Wait now, 15-minute forecast, best time to leave |
| GET / POST | `/api/queue` | List / join (`{name, phone, party, eta}`) |
| GET | `/api/queue/<id>` | Place in line, table-ready time |
| POST | `/api/queue/<id>/leave` | Leave or remove |
| POST | `/api/queue/<id>/seat` | Seat a walk-in when a table is free |
| GET | `/api/host/snapshot` | Everything the desk shows |
| GET | `/api/events` | Activity log |
| GET | `/api/events/stream` | Server-Sent Events: pages refetch when something changes |

## How the numbers are worked out

- **Fit:** a table suits a party if it has enough seats and wastes at most 2 (a couple never takes a 6-top).
- **Busy:** a booking occupies its table for the dining time (90 min for 2, 105 for 3–4, 120 for 5–6) plus a 10-minute reset.
- **Holds:** a booked table is held 45 minutes before the booking. Late guests are released 15 minutes after their time.
- **Walk-in wait:** the queue is seated on paper in joining order (each party gets the earliest suitable table after they arrive), then the new party gets the next one. The same function drives the guest's Live wait page, the queue's "table ready" times and the desk's wait figure, so the guest sees the number the host would quote.
- **Best time to leave:** the forecast is checked every 15 minutes until last seating. Arrival times you can't reach are skipped, and the shortest wait wins (earliest on a tie).
- **Double booking:** every write takes one lock and re-checks the table inside it, so exactly one of two simultaneous bookings succeeds.

## Architecture

```mermaid
flowchart LR
  subgraph Phone
    R[reserve.html]
    W[wait.html]
  end
  subgraph Laptop
    D[desk.html]
    subgraph Flask server
      API[REST API<br/>app.py]
      ENG[engine.py<br/>fit · busy · queue · forecast · desk state]
      SSE[SSE broker]
    end
    DB[(SQLite<br/>smartseat.db)]
  end
  R -- fetch --> API
  W -- fetch --> API
  D -- fetch --> API
  API --> ENG
  API <--> DB
  API -- publish change --> SSE
  SSE -- event stream --> R & W & D
```

## Project layout

```
backend/
  app.py        REST endpoints, SSE, static file serving
  engine.py     pure seating / wait functions (no DB, unit-tested)
  models.py     SQLAlchemy models: tables, table_joins, reservations, waitlist, events, settings
  seed.py       demo data (fictional restaurant, Friday 11 Dec 2026)
  tests/        pytest
frontend/
  index.html  reserve.html  wait.html  desk.html
  css/aurelia.css
  js/common.js  floor3d.js  reserve.js  wait.js  desk.js
  vendor/three.min.js  OrbitControls.js
```

## Not built yet (from the full spec)

React/Vite rewrite, WhatsApp and voice simulators, Claude message parsing, the full backtracking hold check for joined tables, the Simulation Lab and the settings/layout editor. The engine is pure Python, so these slot in on top of it.
